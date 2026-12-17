# Lab 4 — Architecture

The architecture model lives in a single source file: [workspace.dsl](workspace.dsl) (Structurizr DSL). Both diagrams below are **views exported from that model**, not drawn by hand.

## System context view

Who interacts with **Pharmacy Reservation**, and which external system does it depend on?

![System context view of Pharmacy Reservation](context.svg)

## Container view

Which deployable parts and data stores make up **Pharmacy Reservation**, and how do they communicate?

![Container view of Pharmacy Reservation](containers.svg)

| Container | Technology | What it is responsible for |
|---|---|---|
| **Web App** | HTML, JavaScript | browser screens for patients and pharmacists (medicine search, reservation form, pharmacist queue); holds no business rules |
| **API** | Python | REST endpoints and all domain rules: stock availability, per-patient limits (BR-1, BR-2), life-cycle transitions and guard (BR-3..BR-5), and SMS triggering |
| **Database** | SQLite | durable relational storage for branches, pharmacists, medicines, categories, branch stocks, patients, and reservations, enforcing keys and `CHECK` constraints |

Traceability to the earlier models:

- The two **persons** (`Patient`, `Pharmacist`) and the **external system** (`SMS Gateway`) match the actors of the [use case diagram](../1-requirements/README.md) with identical names.
- The three **containers** (`Web App`, `API`, `Database`) match the system participants of the [sequence diagram](../3-behavior/README.md), and every message travels along an arrow of this view (`Web App → API → Database`, `API → SMS Gateway`).

## ADR-001 — Enforce stock and reservation rules on the server inside database transactions

**Status:** accepted

**Context.** In `UC2 Reserve Medicine` (step 4, extensions 4a–4c), the system must verify that a patient requests 1–5 packs, holds fewer than 3 active reservations (BR-2), and does not exceed a branch's `/availableQuantity` (BR-1). At the same time, pharmacists update physical shelf stock and mark reservations `Ready` (BR-3). If stock availability or limit checks were trusted on the client side in the Web App, two patients viewing cached catalog numbers could both reserve the last pack, and a modified browser request could bypass the active-reservation limit.

**Decision.** The **Web App** stays thin and never acts as an authority for business rules. The **API** validates all reservation limits, stock availability, and state transitions inside a single **Database** transaction (`BEGIN IMMEDIATE` in SQLite), reinforced by relational foreign keys and `CHECK` constraints on `branch_stocks` and `reservations`.

**Consequences.**

- ✓ Stock counts and active reservation limits have one authoritative source, preventing overselling caused by stale browser pages.
- ✓ Any future client (such as a mobile app or an in-pharmacy counter terminal) can call the same API without duplicating domain logic.
- ✗ Every validation and reservation action requires a network round-trip to the API (`POST /reservations`), so the Web App cannot accept reservations offline.
- ✗ Even trivial input mistakes (such as requesting 6 packs) hit the API unless the Web App also mirrors non-authoritative hints in the UI.
- ✗ SQLite serializes concurrent write transactions to one database file; if the chain grows from a handful of local branches to hundreds of pharmacies, migrating the Database container to PostgreSQL will be necessary.

**Alternatives that were rejected.** *Validate stock in the Web App against cached catalog data:* avoids an initial server round-trip, but concurrent patients can oversell the last pack and browser validation can be bypassed. *Split Inventory and Reservations into two separate microservices with separate databases:* removes single-file write contention, but turns one local SQL transaction into a distributed saga across two services, adding operational overhead that a small local pharmacy chain does not need.
