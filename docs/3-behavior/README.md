# Lab 3 — Behavior

## Sequence diagram: UC2 Reserve Medicine

```mermaid
sequenceDiagram
    actor Patient
    participant Web as Web App
    participant API
    participant DB as Database
    participant SMS as SMS Gateway

    Note over Patient,Web: Patient selected a medicine and branch from search results (steps 1-2)
    Patient->>Web: reserve(branch, medicine, quantity)
    Web->>API: POST /reservations
    alt quantity outside 1..5 (4a)
        API-->>Web: 400 Bad Request, with pack limit message
        Web-->>Patient: shows pack limit (1 to 5)
    else quantity is within 1..5
        API->>DB: read branch stock, active stock reservations, and patient active reservations
        DB-->>API: stock and reservation rows
        alt patient already has 3 active reservations (4b)
            API-->>Web: 409 Conflict, with active reservations
            Web-->>Patient: shows active reservations
        else available quantity < requested quantity (4c)
            API-->>Web: 409 Conflict, with current available quantity
            Web-->>Patient: shows available quantity
        else reservation is allowed
            API->>DB: insert reservation (Requested, pickupCode)
            DB-->>API: saved reservation
            API-)SMS: send confirmation SMS (pickupCode, branch)
            Note right of API: if SMS fails, keep reservation and log retry (6a)
            API-->>Web: 201 Created, with reservation
            Web-->>Patient: shows reservation summary and pickupCode
        end
    end
```

How it follows the use case ([UC2](../1-requirements/README.md#use-case-specification-uc2-reserve-medicine)):

| Use case | In the diagram |
|---|---|
| steps 1–2: patient selects a medicine and branch; system shows price and available quantity | skipped with a note at the top; loaded earlier via `GET /medicines` (UC1 Search Medicines) |
| steps 3–4: patient submits quantity; system checks limits and available stock | `reserve`, `POST /reservations`, range check (`4a`), and the transactional read from Database |
| extension 4a: quantity outside 1..5 | outer `alt` branch: `400 Bad Request` before hitting Database |
| extension 4b: patient already holds 3 active reservations | first inner `alt` branch: `409 Conflict` returning existing active reservations |
| extension 4c: insufficient available quantity | second inner `alt` branch: `409 Conflict` reporting current available quantity |
| steps 5 and 7: store reservation and show summary | third inner `alt` branch: database insert and `201 Created` reply |
| step 6 and extension 6a: send confirmation SMS without losing the reservation | asynchronous message `-)` to SMS Gateway after commit, with failure logged for retry |

**Web App**, **API**, and **Database** correspond to the containers of the [C4 model](../4-architecture/README.md); **Patient** is a person and **SMS Gateway** is the external system.

## State machine: Reservation

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Requested : reserve / send confirmation SMS
    Requested --> Ready : markReady [branch stock covers Ready + this] / send pickup SMS
    Requested --> Cancelled : cancel / send cancellation SMS
    Ready --> PickedUp : completePickup / deduct branch stock
    Ready --> Cancelled : cancel / send cancellation SMS
    Ready --> Expired : after(24 hours) / send expiry SMS
    PickedUp --> [*]
    Cancelled --> [*]
    Expired --> [*]
```

The states match the five values of `ReservationStatus` in the [class diagram](../2-structure/README.md). The guard `[branch stock covers Ready + this]` protects against shelf discrepancies caused by walk-in counter sales between the time a reservation is `Requested` and the time a pharmacist packs it (BR-3).

## State-event table

Every state meets every event. Each cell specifies **→ State** (transition), **reject** (refused with an error, state unchanged), or **n/a** (event cannot occur in that state).

| State \ Event | markReady | completePickup | cancel | after(24 hours) |
|---|---|---|---|---|
| **Requested** | → Ready, if branch stock covers Ready + this; else reject | reject | → Cancelled | n/a |
| **Ready** | reject | → PickedUp | → Cancelled **(F1)** | → Expired |
| **PickedUp** | reject | reject | reject | n/a |
| **Cancelled** | reject **(F2)** | reject | reject | n/a |
| **Expired** | reject | reject **(F3)** | reject | n/a |

*n/a:* the 24-hour pickup timer runs only while a reservation is `Ready` and stops when it leaves `Ready`.

## Findings

| # | Cell | What the table showed | Decision |
|---|---|---|---|
| **F1** | `Ready × cancel` | The first draft allowed cancellation only from `Requested`. If a patient buys the medicine elsewhere after the pharmacist already packed it, those packs would stay locked off the shelf for the full 24 hours. | Allowed. Added transition **Ready → Cancelled : cancel / send cancellation SMS** (BR-5). Available quantity increases immediately. |
| **F2** | `Cancelled × markReady` | A pharmacist working through a slightly stale queue may try to mark a reservation `Ready` moments after the patient cancelled it. | **Reject** with a 409 conflict error. The API checks the current database status inside a transaction before changing state. |
| **F3** | `Expired × completePickup` | A patient can arrive at the counter after the 24-hour hold expired and present the old pickup code. | **Reject** (`completePickup` is not allowed when `Expired`). Because held stock was already released, the pharmacist must verify current shelf stock and handle it as a new purchase or reservation. |

## Tests that follow from the model

| Test | Events | Expected | Covers |
|---|---|---|---|
| TC1 | `reserve`, `markReady`, `completePickup` | `PickedUp`, branch `quantityOnHand` reduced by reserved quantity | main life-cycle path |
| TC2 | walk-in sale lowers shelf stock below `Ready + requested`; pharmacist runs `markReady` | `markReady` rejected; reservation remains `Requested` | BR-3 guard |
| TC3 | `reserve`, `markReady`, `cancel` | `Cancelled`; branch `/availableQuantity` restored | F1 |
| TC4 | `reserve`, `cancel`, `markReady` | `markReady` rejected; reservation stays `Cancelled` | F2 |
| TC5 | `reserve`, `markReady`, 24 hours elapse (`expire`), then `completePickup` | status becomes `Expired`; subsequent `completePickup` rejected | time event + F3 |

These tests are automated in [tests/test_lifecycle.py](../../tests/test_lifecycle.py) and [tests/test_reservations.py](../../tests/test_reservations.py).
