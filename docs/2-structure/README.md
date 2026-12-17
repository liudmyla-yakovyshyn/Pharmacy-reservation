# Lab 2 — Structure and data

## Class diagram (domain model)

```mermaid
classDiagram
    direction LR
    class Patient {
        fullName
        phone
        email
    }
    class Pharmacist {
        fullName
        licenseNumber
    }
    class Branch {
        name
        address
        openingHours
    }
    class Medicine {
        name
        dosageForm
        unitPrice
        requiresPrescription
    }
    class Category {
        name
    }
    class BranchStock {
        quantityOnHand
        /availableQuantity
    }
    class Reservation {
        quantity
        pickupCode
        createdAt
        readyAt
        status : ReservationStatus
    }
    class ReservationStatus {
        <<enumeration>>
        Requested
        Ready
        PickedUp
        Cancelled
        Expired
    }
    Branch "1" -- "1..*" Pharmacist : employs
    Branch "1" -- "0..*" BranchStock : tracks
    Medicine "1" -- "0..*" BranchStock : stocked in
    Medicine "0..*" -- "1..*" Category : belongs to
    Patient "1" -- "0..*" Reservation : places
    BranchStock "1" -- "0..*" Reservation : reserves from
    Pharmacist "0..1" -- "0..*" Reservation : prepares
    Reservation ..> ReservationStatus
```

How to read it:

- A **Branch** employs one or more **Pharmacists**; each pharmacist works at exactly one branch.
- A **Branch** tracks zero or more **BranchStock** entries; each branch stock entry belongs to exactly one branch.
- A **Medicine** is stocked in zero or more **BranchStock** entries (at different branches); each branch stock entry is for exactly one medicine.
- A **Medicine** belongs to one or more **Categories** (for example Pain Relief, Cold and Flu, Vitamins); a category groups zero or more medicines — many-to-many.
- A **Patient** places zero or more **Reservations** over time; each reservation belongs to exactly one patient.
- A **BranchStock** entry has zero or more **Reservations** against it over time; each reservation reserves packs from exactly one branch stock entry.
- A **Pharmacist** prepares zero or more **Reservations**; a reservation is prepared by zero or one pharmacist (none while `Requested`, one once marked `Ready`).
- `/availableQuantity` is **derived**: `quantityOnHand` minus the sum of `quantity` across all active (`Requested` or `Ready`) reservations for that branch stock. It is computed on demand, not stored.
- Plain associations are used instead of composition because reservation records must remain in history even if a medicine is later discontinued at a branch.

A rule that the diagram cannot show: **a patient can hold at most 3 active reservations (`Requested` or `Ready`) at once, and each reservation must be for 1 to 5 packs without exceeding `/availableQuantity`.**

## ERD

```mermaid
erDiagram
    branches ||--|{ pharmacists : employs
    branches ||--o{ branch_stocks : tracks
    medicines ||--o{ branch_stocks : "stocked in"
    medicines ||--|{ medicine_categories : "belongs to"
    categories ||--o{ medicine_categories : groups
    patients ||--o{ reservations : places
    branch_stocks ||--o{ reservations : "reserves from"
    pharmacists |o--o{ reservations : prepares

    branches {
        integer id PK
        text name
        text address
        text opening_hours
    }
    pharmacists {
        integer id PK
        integer branch_id FK
        text full_name
        text license_number UK
    }
    medicines {
        integer id PK
        text name
        text dosage_form
        real unit_price
        boolean requires_prescription
    }
    categories {
        integer id PK
        text name UK
    }
    medicine_categories {
        integer medicine_id PK, FK
        integer category_id PK, FK
    }
    branch_stocks {
        integer id PK
        integer branch_id FK
        integer medicine_id FK
        integer quantity_on_hand
    }
    patients {
        integer id PK
        text full_name
        text phone UK
        text email UK
    }
    reservations {
        integer id PK
        integer patient_id FK
        integer branch_stock_id FK
        integer pharmacist_id FK
        integer quantity
        text pickup_code UK
        text created_at
        text ready_at
        text status
    }
```

## From the class diagram to the ERD

| In the class diagram | In the ERD | Rule used |
|---|---|---|
| class `Patient` (and every other domain class) | table `patients` (plural, `snake_case`) with `integer id PK` | a class becomes a table with a surrogate primary key `id` |
| `Reservation.pickupCode`, `BranchStock.quantityOnHand` | `reservations.pickup_code UK`, `branch_stocks.quantity_on_hand` | attributes become typed columns (`camelCase` → `snake_case`); unique identifiers get `UK` |
| `Branch "1" -- "1..*" Pharmacist` | `pharmacists.branch_id` FK (`NOT NULL`) | one-to-many: foreign key placed on the "many" side |
| `Branch "1" -- "0..*" BranchStock` and `Medicine "1" -- "0..*" BranchStock` | `branch_stocks.branch_id` FK, `branch_stocks.medicine_id` FK | one-to-many: foreign keys on the "many" side, paired with `UNIQUE(branch_id, medicine_id)` |
| `Patient "1" -- "0..*" Reservation` and `BranchStock "1" -- "0..*" Reservation` | `reservations.patient_id` FK, `reservations.branch_stock_id` FK | one-to-many: non-null foreign keys on `reservations` |
| `Pharmacist "0..1" -- "0..*" Reservation` | `reservations.pharmacist_id` FK (nullable) | optional one-to-many (`0..1`): nullable foreign key on the "many" side |
| `Medicine "0..*" -- "1..*" Category` | join table `medicine_categories (medicine_id PK, FK; category_id PK, FK)` | many-to-many: resolved with a join table whose composite primary key is both foreign keys |
| `status : ReservationStatus` | `reservations.status` (`text`) | enumeration becomes a text column restricted to the 5 enum values via a `CHECK` constraint |
| `BranchStock./availableQuantity` | — | derived attribute: computed by query, never stored |

**Rules the ERD keys cannot express — and where they will be enforced:**

- *At most 3 active (`Requested` or `Ready`) reservations per patient* (BR-2): enforced in the API service inside a database transaction (`src/service.py`).
- *Quantity per reservation is between 1 and 5 packs, `unit_price > 0`, and `quantity_on_hand >= 0`* (BR-1, BR-2): enforced by `CHECK` constraints in the SQLite schema (`src/storage.py`) and validated in `src/service.py`.
- *Requested quantity does not exceed `/availableQuantity`* (BR-1): checked inside a database transaction in `src/service.py`.
- *Minimum multiplicities `1..*`* (every `Medicine` has at least one `Category`, every `Branch` employs at least one `Pharmacist`): enforced by the creation routines in code.
