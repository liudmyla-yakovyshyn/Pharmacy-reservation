# Lab 5 — Build and check

## What was built

One vertical slice covering the main use case **UC2 Reserve Medicine** from an HTTP request down to a SQLite database, together with medicine search (`UC1`, including categories and derived `/availableQuantity`) and the full `Reservation` life cycle (`markReady`, `completePickup`, `cancel`, `expire`).

| File | What it is | Model it follows |
|---|---|---|
| [src/storage.py](../../src/storage.py) | **Database** container: SQLite schema (`DDL_SCRIPT`) and fictional demo seed data | [ERD and mapping table](../2-structure/README.md#erd) |
| [src/lifecycle.py](../../src/lifecycle.py) | `Reservation` state machine — **one transition table** (`RESERVATION_TRANSITIONS`) | [state machine and state-event table](../3-behavior/README.md#state-machine-reservation) |
| [src/sms.py](../../src/sms.py) | `SmsGatewayStub` simulating outgoing SMS delivery and failure logging | [SMS Gateway actor](../1-requirements/README.md) and [C4 external system](../4-architecture/README.md) |
| [src/service.py](../../src/service.py) | domain rules (`UC1`, `UC2`, extensions `4a`–`4c` and `6a`, BR-1..BR-5) inside SQLite transactions | [UC2 specification](../1-requirements/README.md#use-case-specification-uc2-reserve-medicine) and [ADR-001](../4-architecture/README.md#adr-001--enforce-stock-and-reservation-rules-on-the-server-inside-database-transactions) |
| [src/server.py](../../src/server.py) | **API** container: HTTP JSON routes (`GET /medicines`, `POST /reservations`, `GET /reservations/{id}`, `/mark-ready`, `/complete-pickup`, `/cancel`) | [sequence diagram](../3-behavior/README.md#sequence-diagram-uc2-reserve-medicine) and [container view](../4-architecture/README.md#container-view) |
| [tests/test_lifecycle.py](../../tests/test_lifecycle.py) | unit tests verifying every allowed transition and every disallowed state-event cell | [state-event table](../3-behavior/README.md#state-event-table) |
| [tests/test_reservations.py](../../tests/test_reservations.py) | integration and HTTP tests for UC1, UC2, persistence across restarts, extensions `4a`–`4c`/`6a`, and `TC1`–`TC5` | [UC2](../1-requirements/README.md) and [TC1–TC5](../3-behavior/README.md#tests-that-follow-from-the-model) |

## How to run it

Requires **Python 3.10 or newer**; no third-party packages need to be installed. Run commands from the repository root.

Start the API server (creates `pharmacy.db` with demo branches, medicines, categories, pharmacists, and patients):

```bash
python3 src/server.py
```

Run all automated tests:

```bash
python3 -m unittest discover -s tests -v
```

```text
Ran 16 tests in 0.55s

OK
```

### Example requests (Linux, macOS, or Git Bash on Windows)

In a second terminal, browse stocked medicines (UC1):

```bash
curl http://127.0.0.1:8080/medicines
```

1. **Main success scenario (UC2)** — reserve 2 packs of Vitamin D3 (medicine 3, Central Pharmacy has 2 on hand):

```bash
curl -X POST http://127.0.0.1:8080/reservations \
  -H "Content-Type: application/json" \
  -d '{"patientId": 1, "branchId": 1, "medicineId": 3, "quantity": 2}'
```

Response (`201 Created`):

```json
{
  "id": 1,
  "patientId": 1,
  "branchStockId": 3,
  "branchId": 1,
  "medicineId": 3,
  "pharmacistId": null,
  "quantity": 2,
  "pickupCode": "PH-793879",
  "createdAt": "2026-12-17T20:52:14.318402+00:00",
  "readyAt": null,
  "status": "Requested"
}
```

2. **Refused request (extension 4c)** — another patient tries to reserve 1 pack of the same medicine when available quantity is now 0:

```bash
curl -X POST http://127.0.0.1:8080/reservations \
  -H "Content-Type: application/json" \
  -d '{"patientId": 2, "branchId": 1, "medicineId": 3, "quantity": 1}'
```

Response (`409 Conflict`):

```json
{
  "error": "Insufficient available quantity at Central Pharmacy",
  "availableQuantity": 0
}
```

If you restart `python3 src/server.py` and call `curl http://127.0.0.1:8080/reservations/1`, reservation `1` is still returned from `pharmacy.db`. (On Windows, use `python` or `py` if `python3` is not on `PATH`, and run `curl` from Git Bash.)

## The state machine in the code

Every life-cycle transition is decided in one place — `RESERVATION_TRANSITIONS` and `next_reservation_status()` in [src/lifecycle.py](../../src/lifecycle.py):

```python
RESERVATION_TRANSITIONS: dict[tuple[str, str], str] = {
    ("Requested", "markReady"): "Ready",       # guard: [branch stock covers Ready + this] (BR-3)
    ("Requested", "cancel"): "Cancelled",
    ("Ready", "completePickup"): "PickedUp",
    ("Ready", "cancel"): "Cancelled",          # finding F1 (BR-5)
    ("Ready", "expire"): "Expired",            # time event after(24 hours) (BR-4)
}


def next_reservation_status(current_status: str, event: str) -> str:
    """Return the next status for (current_status, event) or raise InvalidTransitionError."""
    target = RESERVATION_TRANSITIONS.get((current_status, event))
    if target is None:
        raise InvalidTransitionError(
            f"Event '{event}' is not allowed when reservation status is '{current_status}'"
        )
    return target
```

Every `(status, event)` pair not listed in `RESERVATION_TRANSITIONS` raises `InvalidTransitionError`, covering every `reject` and `n/a` cell of the Lab 3 state-event table.

## Code against the models

Each row compares one element of Labs 1–4 with the implementation in `src/` and `tests/`.

| # | In the models | In the code | Verdict | Decision |
|---|---|---|---|---|
| 1 | Lab 2 ERD: 8 tables (`branches`, `pharmacists`, `medicines`, `categories`, `medicine_categories`, `branch_stocks`, `patients`, `reservations`), keys, and derived `/availableQuantity` | `DDL_SCRIPT` in `src/storage.py` creates all 8 tables with matching PK/FK/UK/`CHECK` rules (using `INTEGER 0/1` for SQLite boolean `requires_prescription`); `available_quantity()` computes `/availableQuantity` via SQL instead of storing it | convergence | — |
| 2 | Lab 1 UC2 extension `4b` and Lab 3 sequence diagram: return the patient's existing active reservations on conflict | First version of `reserve_medicine()` in `src/service.py` raised `409 Conflict` with only a message string and omitted the list | divergence | **fixed the code:** `ConflictError` now attaches `activeReservations=active_list`, verified by `test_extension_4b_max_three_active_reservations` |
| 3 | Lab 3 state machine: initial arrow `[*] --> Requested : reserve` had no effect | `reserve_medicine()` in `src/service.py` sends a confirmation SMS on creation (UC2 step 6) | divergence | **fixed the model:** updated Lab 3 state machine initial arrow to `reserve / send confirmation SMS` so all models agree with UC2 step 6 |
| 4 | Lab 3 state machine & state-event table: 5 transitions between states, guard BR-3, findings F1–F3 | `RESERVATION_TRANSITIONS` in `src/lifecycle.py` has the exact 5 transitions; `apply_event()` enforces BR-3; `tests/test_lifecycle.py` and `tests/test_reservations.py` cover all cells and `TC1`–`TC5` | convergence | — |
| 5 | Lab 3 time event `after(24 hours)` (BR-4) | Named `expire` in `RESERVATION_TRANSITIONS`; `expire_overdue()` implements the 24-hour cutoff and is tested (`TC5`), but no background scheduler calls it automatically while the server runs | divergence (name), absence (scheduler) | **accept for MVP:** `after(24 hours)` is UML notation mapped by comment to `expire`; adding a periodic scheduler job is deferred until deployment, meaning ready reservations do not expire automatically while the local server sits idle |
| 6 | Lab 3 sequence diagram: `POST /reservations` returns `201`, `400`, or `409` | `src/server.py` also exposes `GET /medicines`, `GET /reservations/{id}`, `/mark-ready`, `/complete-pickup`, `/cancel`, and returns `404` when a referenced patient, branch stock, or reservation does not exist | divergence | **accept:** the Lab 3 sequence diagram models only UC2; the extra routes realize UC1, UC3–UC5, and the state machine events, while `404` handles invalid IDs from a client |
| 7 | Lab 1 UC6 `Update Branch Stock` | No HTTP endpoint yet; branch stock is initialized via `SEED_SCRIPT` in `src/storage.py` (and modified directly in SQL in `TC2`) | absence | **accept for MVP:** Lab 5 builds the vertical slice for UC2 and the reservation life cycle; UC6 is the next slice to build |
| 8 | Lab 4 container **Web App** (HTML, JavaScript) | Not built; requests are sent with `curl` and automated tests | absence | **accept for MVP:** verifying the API and transactional rules first (ADR-001) avoids building UI screens before the contract is stable |
| 9 | Lab 4 external system **SMS Gateway** (HTTPS) | Simulated by `SmsGatewayStub` in `src/sms.py` (stores sent messages and failed retry entries in memory) | absence | **accept for MVP:** avoids external carrier credentials and cost during local testing while still exercising extension `6a` (SMS outage handling) |
| 10 | Lab 1 UC2 precondition: *the patient is signed in* | No authentication layer; `patientId` (and optional `pharmacistId`) is passed directly in the JSON body | absence | **accept for MVP only:** acceptable for local verification, but must be replaced with real authentication before any production use since anyone could submit reservations under another patient's ID |

**What the comparison showed.** The schema, naming, state transitions, and transactional business rules match Labs 1–4 closely. Comparing the code against the specifications caught two real mismatches — one in the code (`4b` missing the active reservations payload, row 2) and one in the Lab 3 state machine (missing initial SMS effect, row 3) — and both were repaired. The remaining gaps (rows 5 and 7–10) are deliberate MVP boundaries documented here so they are not mistaken for finished features.
