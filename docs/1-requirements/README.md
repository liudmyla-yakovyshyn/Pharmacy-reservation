# Lab 1 — Requirements

## Use case diagram

![Use case diagram of Pharmacy Reservation](use-case-diagram.svg)

Source: [use-case-diagram.puml](use-case-diagram.puml)

| Actor | Kind | What they want from the system |
|---|---|---|
| **Patient** | primary, a person | search available medicines at nearby branches, reserve packs for counter pickup, and cancel reservations that are no longer needed |
| **Pharmacist** | primary, a person | update shelf stock levels, prepare reserved packs for pickup, cancel unfulfillable reservations, and record pickups at the counter |
| **SMS Gateway** | supporting, an external system | used by the system to deliver reservation confirmations, pickup codes, and cancellation or expiry notices to patients |

## Use case specification: UC2 Reserve Medicine

| Field | Content |
|---|---|
| **Primary actor** | Patient |
| **Level** | user goal |
| **Precondition** | The patient is signed in and has a phone number on file. |
| **Success guarantee** | A `Reservation` with status `Requested` and a unique pickup code is stored for this patient, branch stock, and quantity; the branch's available quantity decreases accordingly; a confirmation SMS is sent (or logged for retry) via the SMS Gateway. |

**Main success scenario**

1. Patient chooses a medicine and a pharmacy branch from the search results.
2. System shows the medicine's name, dosage form, unit price, prescription requirement, and the branch's available quantity.
3. Patient enters the desired quantity (1 to 5 packs) and submits the reservation.
4. System checks that the quantity is between 1 and 5, that the patient has fewer than 3 active reservations, and that the branch's available quantity is at least the requested quantity.
5. System stores the reservation with status `Requested` and generates a unique pickup code.
6. System sends a confirmation SMS with the pickup code and branch address through the SMS Gateway.
7. System shows the patient the reservation summary, pickup code, and status `Requested`.

**Extensions**

- **4a.** The requested quantity is less than 1 or greater than 5 (BR-2):
  System refuses the reservation and explains the per-reservation limit of 1 to 5 packs. The use case continues at step 3.
- **4b.** The patient already holds 3 active reservations (`Requested` or `Ready`, BR-2):
  System refuses the new reservation and shows the patient's existing active reservations. The use case ends.
- **4c.** The branch's available quantity is less than the requested quantity (BR-1):
  System refuses the reservation and reports the current available quantity at that branch. The use case continues at step 1.
- **6a.** The SMS Gateway does not respond or rejects the request:
  System keeps the stored `Requested` reservation and logs the failed SMS for retry. The use case continues at step 7.

**Terms used above.**
- *Available quantity*: a branch's physical `quantityOnHand` for a medicine minus the sum of quantities of all *active* reservations for that medicine at that branch.
- *Active reservation*: a reservation whose status is `Requested` or `Ready`.
- *Pickup code*: a short unique identifier (for example `PH-482910`) used by the pharmacist at the counter to locate the reservation.
