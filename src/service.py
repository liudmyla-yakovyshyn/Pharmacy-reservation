"""Domain service implementing UC2 Reserve Medicine and Reservation life-cycle operations."""
from __future__ import annotations

import secrets
import sqlite3
from datetime import datetime, timezone
from typing import Any

from .lifecycle import (
    HOLD_DURATION,
    InvalidTransitionError,
    next_reservation_status,
)
from .sms import SmsDeliveryError, SmsGatewayStub

MAX_PACKS_PER_RESERVATION = 5
MAX_ACTIVE_RESERVATIONS_PER_PATIENT = 3


class ValidationError(Exception):
    """Input violates a simple rule such as pack range (HTTP 400)."""

    def __init__(self, message: str, **payload: Any) -> None:
        super().__init__(message)
        self.payload = payload


class ConflictError(Exception):
    """Operation conflicts with domain state or business rules (HTTP 409)."""

    def __init__(self, message: str, **payload: Any) -> None:
        super().__init__(message)
        self.payload = payload


class ResourceNotFoundError(Exception):
    """Referenced patient, branch stock, pharmacist, or reservation does not exist (HTTP 404)."""


class ReservationService:
    """Executes reservation rules inside SQLite transactions (ADR-001)."""

    def __init__(self, db: sqlite3.Connection, sms_gateway: SmsGatewayStub | None = None) -> None:
        self.db = db
        self.sms_gateway = sms_gateway or SmsGatewayStub()

    def _serialize_reservation(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "patientId": row["patient_id"],
            "branchStockId": row["branch_stock_id"],
            "branchId": row["branch_id"],
            "medicineId": row["medicine_id"],
            "pharmacistId": row["pharmacist_id"],
            "quantity": row["quantity"],
            "pickupCode": row["pickup_code"],
            "createdAt": row["created_at"],
            "readyAt": row["ready_at"],
            "status": row["status"],
        }

    def _fetch_reservation_row(self, reservation_id: int) -> sqlite3.Row:
        row = self.db.execute(
            """
            SELECT r.*, bs.branch_id, bs.medicine_id, bs.quantity_on_hand,
                   b.name AS branch_name, b.address AS branch_address,
                   m.name AS medicine_name, p.phone AS patient_phone
            FROM reservations r
            JOIN branch_stocks bs ON bs.id = r.branch_stock_id
            JOIN branches b ON b.id = bs.branch_id
            JOIN medicines m ON m.id = bs.medicine_id
            JOIN patients p ON p.id = r.patient_id
            WHERE r.id = ?
            """,
            (reservation_id,),
        ).fetchone()
        if row is None:
            raise ResourceNotFoundError(f"Reservation {reservation_id} was not found")
        return row

    def get_reservation(self, reservation_id: int) -> dict[str, Any]:
        return self._serialize_reservation(self._fetch_reservation_row(reservation_id))

    def active_reservations_for_patient(self, patient_id: int) -> list[dict[str, Any]]:
        rows = self.db.execute(
            """
            SELECT r.*, bs.branch_id, bs.medicine_id
            FROM reservations r
            JOIN branch_stocks bs ON bs.id = r.branch_stock_id
            WHERE r.patient_id = ? AND r.status IN ('Requested', 'Ready')
            ORDER BY r.id
            """,
            (patient_id,),
        ).fetchall()
        return [self._serialize_reservation(row) for row in rows]

    def available_quantity(self, branch_stock_id: int) -> int:
        """Compute derived /availableQuantity = quantity_on_hand - sum(active reservations)."""
        row = self.db.execute(
            """
            SELECT bs.quantity_on_hand - COALESCE(
                (SELECT SUM(r.quantity) FROM reservations r
                 WHERE r.branch_stock_id = bs.id AND r.status IN ('Requested', 'Ready')),
                0
            ) AS available_qty
            FROM branch_stocks bs
            WHERE bs.id = ?
            """,
            (branch_stock_id,),
        ).fetchone()
        if row is None:
            raise ResourceNotFoundError(f"Branch stock {branch_stock_id} was not found")
        return int(row["available_qty"])

    def _categories_for_medicine(self, medicine_id: int) -> list[str]:
        rows = self.db.execute(
            """
            SELECT c.name
            FROM medicine_categories mc
            JOIN categories c ON c.id = mc.category_id
            WHERE mc.medicine_id = ?
            ORDER BY c.name
            """,
            (medicine_id,),
        ).fetchall()
        return [str(r["name"]) for r in rows]

    def list_medicines(self, branch_id: int | None = None) -> list[dict[str, Any]]:
        """UC1 Search Medicines: list stocked medicines with categories and computed availableQuantity."""
        query = """
            SELECT bs.id AS branch_stock_id, bs.branch_id, b.name AS branch_name,
                   b.address AS branch_address, m.id AS medicine_id, m.name AS medicine_name,
                   m.dosage_form, m.unit_price, m.requires_prescription, bs.quantity_on_hand
            FROM branch_stocks bs
            JOIN branches b ON b.id = bs.branch_id
            JOIN medicines m ON m.id = bs.medicine_id
        """
        params: tuple[Any, ...] = ()
        if branch_id is not None:
            query += " WHERE bs.branch_id = ?"
            params = (branch_id,)
        query += " ORDER BY bs.branch_id, m.id"
        rows = self.db.execute(query, params).fetchall()
        result = []
        for r in rows:
            result.append(
                {
                    "branchStockId": r["branch_stock_id"],
                    "branchId": r["branch_id"],
                    "branchName": r["branch_name"],
                    "branchAddress": r["branch_address"],
                    "medicineId": r["medicine_id"],
                    "name": r["medicine_name"],
                    "dosageForm": r["dosage_form"],
                    "unitPrice": r["unit_price"],
                    "requiresPrescription": bool(r["requires_prescription"]),
                    "categories": self._categories_for_medicine(int(r["medicine_id"])),
                    "quantityOnHand": r["quantity_on_hand"],
                    "availableQuantity": max(0, self.available_quantity(int(r["branch_stock_id"]))),
                }
            )
        return result

    def _generate_pickup_code(self) -> str:
        return f"PH-{secrets.randbelow(900000) + 100000}"

    def _send_sms_safe(self, phone: str, text: str, now: datetime) -> None:
        """Extension 6a: SMS failure must not undo a committed reservation."""
        try:
            self.sms_gateway.send(phone, text, now)
        except SmsDeliveryError:
            pass

    def reserve_medicine(
        self,
        patient_id: int,
        branch_id: int,
        medicine_id: int,
        quantity: int,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """UC2 Reserve Medicine, steps 4 to 6 of the main success scenario."""
        now = now or datetime.now(timezone.utc)

        # Extension 4a: pack quantity must be an integer between 1 and 5 (BR-2)
        if isinstance(quantity, bool) or not isinstance(quantity, int) or not (1 <= quantity <= MAX_PACKS_PER_RESERVATION):
            raise ValidationError(
                f"Quantity must be between 1 and {MAX_PACKS_PER_RESERVATION} packs"
            )

        self.db.execute("BEGIN IMMEDIATE")
        try:
            patient = self.db.execute(
                "SELECT id, full_name, phone FROM patients WHERE id = ?",
                (patient_id,),
            ).fetchone()
            if patient is None:
                raise ResourceNotFoundError(f"Patient {patient_id} was not found")

            stock = self.db.execute(
                """
                SELECT bs.id, bs.quantity_on_hand, b.name AS branch_name,
                       b.address AS branch_address, m.name AS medicine_name
                FROM branch_stocks bs
                JOIN branches b ON b.id = bs.branch_id
                JOIN medicines m ON m.id = bs.medicine_id
                WHERE bs.branch_id = ? AND bs.medicine_id = ?
                """,
                (branch_id, medicine_id),
            ).fetchone()
            if stock is None:
                raise ResourceNotFoundError(
                    f"Medicine {medicine_id} is not stocked at branch {branch_id}"
                )

            # Extension 4b: patient cannot hold more than 3 active reservations (BR-2)
            active_list = self.active_reservations_for_patient(patient_id)
            if len(active_list) >= MAX_ACTIVE_RESERVATIONS_PER_PATIENT:
                raise ConflictError(
                    "Patient already has 3 active reservations",
                    activeReservations=active_list,
                )

            # Extension 4c: branch available quantity must cover requested quantity (BR-1)
            avail = self.available_quantity(int(stock["id"]))
            if avail < quantity:
                raise ConflictError(
                    f"Insufficient available quantity at {stock['branch_name']}",
                    availableQuantity=max(0, avail),
                )

            reservation_id: int | None = None
            pickup_code = ""
            for _ in range(5):
                pickup_code = self._generate_pickup_code()
                try:
                    cursor = self.db.execute(
                        """
                        INSERT INTO reservations
                            (patient_id, branch_stock_id, pharmacist_id, quantity, pickup_code, created_at, ready_at, status)
                        VALUES (?, ?, NULL, ?, ?, ?, NULL, 'Requested')
                        """,
                        (patient_id, stock["id"], quantity, pickup_code, now.isoformat()),
                    )
                    reservation_id = int(cursor.lastrowid)
                    break
                except sqlite3.IntegrityError:
                    continue
            if reservation_id is None:
                raise ConflictError("Could not allocate a unique pickup code")

            self.db.execute("COMMIT")
        except Exception:
            self.db.execute("ROLLBACK")
            raise

        # Step 6 and extension 6a: send confirmation SMS asynchronously after commit
        self._send_sms_safe(
            patient["phone"],
            f"Reservation {pickup_code} requested for {quantity}x {stock['medicine_name']} at {stock['branch_name']} ({stock['branch_address']}).",
            now,
        )
        return self.get_reservation(reservation_id)

    def apply_event(
        self,
        reservation_id: int,
        event: str,
        pharmacist_id: int | None = None,
        now: datetime | None = None,
    ) -> dict[str, Any]:
        """Apply a life-cycle event (markReady, completePickup, cancel, expire) to a reservation."""
        now = now or datetime.now(timezone.utc)
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = self._fetch_reservation_row(reservation_id)
            try:
                new_status = next_reservation_status(row["status"], event)
            except InvalidTransitionError as exc:
                raise ConflictError(str(exc)) from None

            if event == "markReady":
                # Guard BR-3: physical quantity_on_hand must cover all Ready reservations + this one
                ready_qty = int(
                    self.db.execute(
                        "SELECT COALESCE(SUM(quantity), 0) FROM reservations WHERE branch_stock_id = ? AND status = 'Ready'",
                        (row["branch_stock_id"],),
                    ).fetchone()[0]
                )
                if ready_qty + row["quantity"] > row["quantity_on_hand"]:
                    raise ConflictError(
                        "Branch shelf stock cannot cover this reservation",
                        quantityOnHand=row["quantity_on_hand"],
                        alreadyReady=ready_qty,
                    )
                if pharmacist_id is not None:
                    pharm = self.db.execute(
                        "SELECT id, branch_id FROM pharmacists WHERE id = ?",
                        (pharmacist_id,),
                    ).fetchone()
                    if pharm is None:
                        raise ResourceNotFoundError(f"Pharmacist {pharmacist_id} was not found")
                    if pharm["branch_id"] != row["branch_id"]:
                        raise ConflictError("Pharmacist does not work at this reservation's branch")
                self.db.execute(
                    "UPDATE reservations SET status = ?, ready_at = ?, pharmacist_id = COALESCE(?, pharmacist_id) WHERE id = ?",
                    (new_status, now.isoformat(), pharmacist_id, reservation_id),
                )
            elif event == "completePickup":
                # Effect: deduct physical branch stock on handover
                if row["quantity_on_hand"] < row["quantity"]:
                    raise ConflictError("Branch stock on hand is insufficient for handover")
                self.db.execute(
                    "UPDATE branch_stocks SET quantity_on_hand = quantity_on_hand - ? WHERE id = ?",
                    (row["quantity"], row["branch_stock_id"]),
                )
                self.db.execute(
                    "UPDATE reservations SET status = ? WHERE id = ?",
                    (new_status, reservation_id),
                )
            else:
                self.db.execute(
                    "UPDATE reservations SET status = ? WHERE id = ?",
                    (new_status, reservation_id),
                )
            self.db.execute("COMMIT")
        except Exception:
            self.db.execute("ROLLBACK")
            raise

        # SMS effects after commit
        if event == "markReady":
            self._send_sms_safe(
                row["patient_phone"],
                f"Reservation {row['pickup_code']} is ready for pickup at {row['branch_name']} for 24 hours.",
                now,
            )
        elif event == "cancel":
            self._send_sms_safe(
                row["patient_phone"],
                f"Reservation {row['pickup_code']} has been cancelled.",
                now,
            )
        elif event == "expire":
            self._send_sms_safe(
                row["patient_phone"],
                f"Reservation {row['pickup_code']} expired after 24 hours.",
                now,
            )

        return self.get_reservation(reservation_id)

    def expire_overdue(self, now: datetime | None = None) -> list[dict[str, Any]]:
        """Apply after(24 hours) time event to all Ready reservations past their hold window (BR-4)."""
        now = now or datetime.now(timezone.utc)
        cutoff = (now - HOLD_DURATION).isoformat()
        overdue_rows = self.db.execute(
            "SELECT id FROM reservations WHERE status = 'Ready' AND ready_at IS NOT NULL AND ready_at <= ?",
            (cutoff,),
        ).fetchall()
        return [self.apply_event(int(r["id"]), "expire", now=now) for r in overdue_rows]
