# AI log

One short entry per lab — a few honest lines are enough.
If you did not use AI in a lab, write one line instead: "Lab 2 — AI not used."
Never give an AI tool passwords, keys or other people's personal data.

## Lab 1 — 2026-12-17

| | |
|---|---|
| **Tool** | ChatGPT |
| **What I asked** | After committing my draft `use-case-diagram.puml` and `docs/1-requirements/README.md`, I asked for a short checklist review (verb+noun names, vague validation wording, missing extension endings) without rewriting the files. |
| **What I accepted** | Replaced the vague step 4 ("validates the reservation request") with the three concrete checks (1–5 packs, fewer than 3 active reservations, sufficient available quantity), added explicit endings (`continues at step 3` / `step 1` / `ends`) to extensions `4a`–`4c`, and added the short glossary of terms below the specification. Verified against every line of the Lab 1 checklist. |
| **What I rejected, and why** | Rejected splitting `UC3 Cancel Reservation` into separate `Patient Cancel` and `Pharmacist Cancel` use cases and rejected adding `«include» Verify Phone Number`: both roles share one cancellation goal, and having a phone number on file is already a precondition rather than a separate goal. |

## Lab 2 — 2026-12-17

| | |
|---|---|
| **Tool** | ChatGPT |
| **What I asked** | After committing my draft of `docs/2-structure/README.md`, I pasted the UC2 specification and the Lab 2 page to check domain purity, bidirectional multiplicity readings, and crow's-foot alignment in the ERD. |
| **What I accepted** | Changed `Pharmacist`–`Reservation` multiplicity from `1` to `0..1` (and `pharmacists \|o--o{ reservations` with a nullable `pharmacist_id` FK in the ERD) because a newly `Requested` reservation has no pharmacist assigned yet; also added the explicit notes for `/availableQuantity` and why plain associations are used instead of composition. Checked both Mermaid diagrams by rendering them. |
| **What I rejected, and why** | Rejected adding an abstract `User` superclass for `Patient` and `Pharmacist` and rejected adding a separate `Prescription` class: `Patient` and `Pharmacist` share only a name and store different domain data (`phone`/`email` vs. `licenseNumber`), and a boolean `requiresPrescription` on `Medicine` is enough for reservation scope. |

## Lab 3 — 2026-12-17

| | |
|---|---|
| **Tool** | ChatGPT |
| **What I asked** | After committing my Lab 3 draft and findings `F1`–`F2`, I pasted UC2, `ReservationStatus`, and `docs/3-behavior/README.md` to check for missing replies, step mismatches, and dangerous state-event edge cases (races or timeouts). |
| **What I accepted** | Added finding **F3** (`Expired × completePickup`) for a patient arriving after the 24-hour pickup window and added `TC5` to test it; also restructured the sequence diagram so extension `4a` (invalid quantity) returns `400 Bad Request` before querying the database. Checked both Mermaid diagrams and every cell of the state-event table manually. |
| **What I rejected, and why** | Rejected adding intermediate states `Packing` and `PendingSms`: packing takes a couple of minutes at the counter and SMS retry is an operational detail, so extra states would complicate `ReservationStatus` without helping patients or pharmacists. |

## Lab 4 — 2026-12-17

| | |
|---|---|
| **Tool** | ChatGPT |
| **What I asked** | After committing `workspace.dsl` and `docs/4-architecture/README.md`, I pasted them together with `use-case-diagram.puml` and the Lab 3 sequence diagram for a quick check of actor/container name consistency and missing technical trade-offs in ADR-001. |
| **What I accepted** | Added the SQLite single-file write-serialization cost to ADR-001's consequences and documented why splitting Inventory and Reservations into two separate services was rejected. Verified all element names against Labs 1 and 3 and checked both exported SVGs. |
| **What I rejected, and why** | Rejected adding a Redis cache container for medicine search and a separate message queue container for SMS delivery: every extra container adds deployment and monitoring overhead that a small local pharmacy chain does not need. |

## Lab 5 — 2026-12-17

| | |
|---|---|
| **Tool** | ChatGPT |
| **What I asked** | Asked for help drafting the `BaseHTTPRequestHandler` JSON request/response boilerplate in `src/server.py`, and after committing my working code and draft comparison table, ran a read-only consistency check across all five lab pages, `src/`, and `tests/`. |
| **What I accepted** | Adapted the JSON helper methods in `src/server.py`, and repaired two confirmed mismatches: returning `activeReservations` on `409 Conflict` for extension `4b` and adding `/ send confirmation SMS` to the initial arrow of the Lab 3 state machine. Verified by running all 16 automated tests and live HTTP requests. |
| **What I rejected, and why** | Rejected rewriting the backend with Flask + SQLAlchemy (standard library `http.server` and `sqlite3` require zero installation on another machine) and rejected adding an in-memory stock cache that would contradict ADR-001's single transactional source of truth. |
