# Pharmacy Reservation

Pharmacy Reservation is a web system for a local chain of neighborhood pharmacies. Patients search for medicines across nearby branches and reserve packs for same-day counter pickup; pharmacists check shelf stock, prepare reserved packs, and complete handover at the counter. Today patients have to call branches one by one or walk from pharmacy to pharmacy only to discover the last pack was just sold, while staff rely on paper hold notes that get lost and keep unclaimed medicines off the shelf indefinitely.

| | |
|---|---|
| **Author** | Yakovyshyn Liudmyla, IPZ-33 |
| **Roles** | Patient, Pharmacist |
| **Main use case** | UC2 Reserve Medicine |
| **Entity with a life cycle** | Reservation: Requested → Ready, PickedUp, Cancelled or Expired |
| **External system** | SMS Gateway (simulated in Lab 5: the code records outgoing messages in a stub instead of calling a mobile carrier) |

## Labs

| Lab | What is in it | Page |
|---|---|---|
| 1 — Requirements | use case diagram; specification of UC2 | [docs/1-requirements](docs/1-requirements/README.md) |
| 2 — Structure and data | class diagram; ERD; how one maps to the other | [docs/2-structure](docs/2-structure/README.md) |
| 3 — Behavior | one sequence diagram; one state machine with its state-event table | [docs/3-behavior](docs/3-behavior/README.md) |
| 4 — Architecture | C4 model: system context and container views; one decision record | [docs/4-architecture](docs/4-architecture/README.md) |
| 5 — Build and check | the code of the main use case, and the code compared with the models | [docs/5-build](docs/5-build/README.md) |

How AI was used: [docs/ai-log.md](docs/ai-log.md).

## Business rules

| # | Rule |
|---|---|
| BR-1 | A branch's *available quantity* of a medicine is its `quantityOnHand` minus the total quantity of all *active* (`Requested` or `Ready`) reservations for that medicine at that branch. A new reservation cannot exceed the available quantity. |
| BR-2 | A patient may reserve between 1 and 5 packs in a single reservation and hold at most 3 *active* (`Requested` or `Ready`) reservations at the same time. |
