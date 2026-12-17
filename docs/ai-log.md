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
