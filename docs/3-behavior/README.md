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
    API->>DB: read branch stock, active stock reservations, and patient active reservations
    DB-->>API: stock and reservation rows
    alt quantity outside 1..5 (4a)
        API-->>Web: 400 Bad Request, with pack limit message
        Web-->>Patient: shows pack limit (1 to 5)
    else patient already has 3 active reservations (4b)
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
```

How it follows the use case ([UC2](../1-requirements/README.md#use-case-specification-uc2-reserve-medicine)):

| Use case | In the diagram |
|---|---|
| steps 1–2: patient selects a medicine and branch; system shows price and available quantity | skipped with a note at the top; loaded earlier via `GET /medicines` (UC1 Search Medicines) |
| steps 3–4: patient submits quantity; system checks limits and available stock | `reserve`, `POST /reservations`, and the read from Database |
| extension 4a: quantity outside 1..5 | `400 Bad Request` branch with the per-reservation limit |
| extension 4b: patient already holds 3 active reservations | `409 Conflict` branch returning existing active reservations |
| extension 4c: insufficient available quantity | `409 Conflict` branch reporting current available quantity |
| steps 5 and 7: store reservation and show summary | database insert and `201 Created` reply |
| step 6 and extension 6a: send confirmation SMS without losing the reservation | asynchronous message `-)` to SMS Gateway after commit, with failure logged for retry |

## State machine: Reservation

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Requested : reserve
    Requested --> Ready : markReady [branch stock covers Ready + this] / send pickup SMS
    Requested --> Cancelled : cancel / send cancellation SMS
    Ready --> PickedUp : completePickup / deduct branch stock
    Ready --> Expired : after(24 hours) / send expiry SMS
    PickedUp --> [*]
    Cancelled --> [*]
    Expired --> [*]
```

The states are the five values of `ReservationStatus` in the [class diagram](../2-structure/README.md).

## State-event table

| State \ Event | markReady | completePickup | cancel | after(24 hours) |
|---|---|---|---|---|
| **Requested** | → Ready, if branch stock covers Ready + this; else reject | reject | → Cancelled | n/a |
| **Ready** | reject | → PickedUp | reject | → Expired |
| **PickedUp** | reject | reject | reject | n/a |
| **Cancelled** | reject | reject | reject | n/a |
| **Expired** | reject | reject | reject | n/a |

*n/a:* the 24-hour pickup timer starts only when a reservation enters `Ready` and stops once it leaves `Ready`.
