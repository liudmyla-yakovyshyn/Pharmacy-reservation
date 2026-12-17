"""Integration tests for UC2 Reserve Medicine, extensions, persistence, and TC1-TC5."""
from __future__ import annotations

import json
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from src.server import create_server
from src.service import ConflictError, ReservationService, ValidationError
from src.sms import SmsGatewayStub
from src.storage import open_db


class ReservationServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.db = open_db(":memory:", seed=True)
        self.sms = SmsGatewayStub()
        self.service = ReservationService(self.db, self.sms)
        self.t0 = datetime(2026, 12, 17, 10, 0, tzinfo=timezone.utc)
        self.addCleanup(self.db.close)

    def test_uc1_list_medicines_includes_categories_and_availability(self) -> None:
        items = self.service.list_medicines(branch_id=1)
        by_med = {item["medicineId"]: item for item in items}
        self.assertEqual(by_med[2]["categories"], ["Cold and Flu", "Pain Relief"])
        self.assertEqual(by_med[3]["availableQuantity"], 2)

    def test_uc2_main_success_scenario_and_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_file = Path(tmp) / "pharmacy-test.db"
            db1 = open_db(db_file, seed=True)
            sms1 = SmsGatewayStub()
            svc1 = ReservationService(db1, sms1)

            created = svc1.reserve_medicine(patient_id=1, branch_id=1, medicine_id=1, quantity=2, now=self.t0)
            self.assertEqual(created["status"], "Requested")
            self.assertEqual(created["quantity"], 2)
            self.assertTrue(created["pickupCode"].startswith("PH-"))
            self.assertEqual(len(sms1.sent), 1)
            self.assertEqual(svc1.available_quantity(created["branchStockId"]), 4)
            db1.close()

            # Reopen database from disk to verify persistence after restart
            db2 = open_db(db_file, seed=False)
            svc2 = ReservationService(db2, SmsGatewayStub())
            reloaded = svc2.get_reservation(created["id"])
            self.assertEqual(reloaded["pickupCode"], created["pickupCode"])
            self.assertEqual(reloaded["status"], "Requested")
            self.assertEqual(svc2.available_quantity(reloaded["branchStockId"]), 4)
            db2.close()

    def test_extension_4a_quantity_out_of_range(self) -> None:
        for bad_qty in (0, -1, 6):
            with self.assertRaises(ValidationError):
                self.service.reserve_medicine(1, 1, 1, bad_qty, now=self.t0)

    def test_extension_4b_max_three_active_reservations(self) -> None:
        self.service.reserve_medicine(1, 1, 1, 1, now=self.t0)
        self.service.reserve_medicine(1, 1, 2, 1, now=self.t0)
        self.service.reserve_medicine(1, 2, 1, 1, now=self.t0)

        with self.assertRaises(ConflictError) as ctx:
            self.service.reserve_medicine(1, 2, 4, 1, now=self.t0)
        self.assertEqual(len(ctx.exception.payload["activeReservations"]), 3)

    def test_extension_4c_insufficient_available_quantity(self) -> None:
        # Branch 1, medicine 3 (Vitamin D3) has quantity_on_hand = 2
        with self.assertRaises(ConflictError) as ctx:
            self.service.reserve_medicine(1, 1, 3, 3, now=self.t0)
        self.assertEqual(ctx.exception.payload["availableQuantity"], 2)

    def test_extension_6a_sms_failure_does_not_lose_reservation(self) -> None:
        failing_sms = SmsGatewayStub(fail_delivery=True)
        svc = ReservationService(self.db, failing_sms)
        created = svc.reserve_medicine(1, 1, 1, 1, now=self.t0)
        self.assertEqual(created["status"], "Requested")
        self.assertEqual(len(failing_sms.failed_retries), 1)

    def test_tc1_main_lifecycle_deducts_stock_on_pickup(self) -> None:
        res = self.service.reserve_medicine(1, 1, 1, 2, now=self.t0)
        ready = self.service.apply_event(res["id"], "markReady", pharmacist_id=1, now=self.t0 + timedelta(minutes=15))
        self.assertEqual(ready["status"], "Ready")
        self.assertEqual(ready["pharmacistId"], 1)

        picked = self.service.apply_event(res["id"], "completePickup", now=self.t0 + timedelta(hours=2))
        self.assertEqual(picked["status"], "PickedUp")
        on_hand = self.db.execute("SELECT quantity_on_hand FROM branch_stocks WHERE id = ?", (res["branchStockId"],)).fetchone()[0]
        self.assertEqual(on_hand, 4)

    def test_tc2_guard_blocks_mark_ready_when_shelf_stock_drops(self) -> None:
        r1 = self.service.reserve_medicine(1, 1, 1, 3, now=self.t0)
        r2 = self.service.reserve_medicine(2, 1, 1, 2, now=self.t0)
        # Walk-in counter sale reduces physical quantity_on_hand from 6 to 4
        self.db.execute("UPDATE branch_stocks SET quantity_on_hand = 4 WHERE id = ?", (r1["branchStockId"],))

        self.service.apply_event(r1["id"], "markReady", pharmacist_id=1, now=self.t0)
        with self.assertRaises(ConflictError):
            self.service.apply_event(r2["id"], "markReady", pharmacist_id=1, now=self.t0)
        self.assertEqual(self.service.get_reservation(r2["id"])["status"], "Requested")

    def test_tc3_finding_f1_cancel_from_ready_releases_stock(self) -> None:
        res = self.service.reserve_medicine(1, 1, 3, 2, now=self.t0)
        self.service.apply_event(res["id"], "markReady", pharmacist_id=1, now=self.t0)
        self.assertEqual(self.service.available_quantity(res["branchStockId"]), 0)

        cancelled = self.service.apply_event(res["id"], "cancel", now=self.t0 + timedelta(hours=1))
        self.assertEqual(cancelled["status"], "Cancelled")
        self.assertEqual(self.service.available_quantity(res["branchStockId"]), 2)

    def test_tc4_finding_f2_mark_ready_after_cancel_rejected(self) -> None:
        res = self.service.reserve_medicine(1, 1, 1, 1, now=self.t0)
        self.service.apply_event(res["id"], "cancel", now=self.t0)
        with self.assertRaises(ConflictError):
            self.service.apply_event(res["id"], "markReady", pharmacist_id=1, now=self.t0)
        self.assertEqual(self.service.get_reservation(res["id"])["status"], "Cancelled")

    def test_tc5_finding_f3_expiry_after_24h_and_late_pickup_rejected(self) -> None:
        res = self.service.reserve_medicine(1, 1, 1, 2, now=self.t0)
        ready_time = self.t0 + timedelta(minutes=10)
        self.service.apply_event(res["id"], "markReady", pharmacist_id=1, now=ready_time)

        self.assertEqual(self.service.expire_overdue(now=ready_time + timedelta(hours=23, minutes=59)), [])
        expired = self.service.expire_overdue(now=ready_time + timedelta(hours=24))
        self.assertEqual([r["status"] for r in expired], ["Expired"])

        with self.assertRaises(ConflictError):
            self.service.apply_event(res["id"], "completePickup", now=ready_time + timedelta(hours=25))

    def test_http_reserve_success_and_extensions_4a_4c(self) -> None:
        server = create_server(db_path=":memory:", port=0, seed=True)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.db.close)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)

        url = f"http://127.0.0.1:{port}/reservations"

        # Extension 4a: invalid quantity -> 400 Bad Request
        bad_req = Request(
            url,
            data=json.dumps({"patientId": 1, "branchId": 1, "medicineId": 3, "quantity": 6}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as bad_ctx:
            urlopen(bad_req)
        self.assertEqual(bad_ctx.exception.code, 400)
        bad_ctx.exception.close()

        # Success -> 201 Created
        ok_req = Request(
            url,
            data=json.dumps({"patientId": 1, "branchId": 1, "medicineId": 3, "quantity": 2}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(ok_req) as resp:
            self.assertEqual(resp.status, 201)
            body = json.loads(resp.read().decode())
            self.assertEqual(body["status"], "Requested")
            self.assertEqual(body["quantity"], 2)

        # Extension 4c: insufficient available quantity -> 409 Conflict
        fail_req = Request(
            url,
            data=json.dumps({"patientId": 2, "branchId": 1, "medicineId": 3, "quantity": 1}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as ctx:
            urlopen(fail_req)
        self.assertEqual(ctx.exception.code, 409)
        err_body = json.loads(ctx.exception.read().decode())
        ctx.exception.close()
        self.assertEqual(err_body["availableQuantity"], 0)


if __name__ == "__main__":
    unittest.main()
