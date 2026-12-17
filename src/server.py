"""HTTP API container for Pharmacy Reservation.

Run from repository root:
    python3 src/server.py
"""
from __future__ import annotations

import json
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.service import (
    ConflictError,
    ReservationService,
    ResourceNotFoundError,
    ValidationError,
)
from src.sms import SmsGatewayStub
from src.storage import open_db

RESERVATION_ITEM_RE = re.compile(r"^/reservations/(\d+)$")
RESERVATION_ACTION_RE = re.compile(r"^/reservations/(\d+)/(mark-ready|complete-pickup|cancel)$")

ACTION_TO_EVENT = {
    "mark-ready": "markReady",
    "complete-pickup": "completePickup",
    "cancel": "cancel",
}


def make_handler(service: ReservationService) -> type[BaseHTTPRequestHandler]:
    class PharmacyRequestHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/medicines":
                query = parse_qs(parsed.query)
                branch_id = None
                if "branchId" in query:
                    try:
                        branch_id = int(query["branchId"][0])
                    except ValueError:
                        return self._send_json(400, {"error": "branchId must be an integer"})
                return self._send_json(200, service.list_medicines(branch_id=branch_id))

            match = RESERVATION_ITEM_RE.match(parsed.path)
            if match:
                return self._execute(200, service.get_reservation, int(match.group(1)))

            self._send_json(404, {"error": "Route not found"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/reservations":
                body = self._read_json()
                if body is None:
                    return self._send_json(400, {"error": "Invalid JSON body"})
                required = ("patientId", "branchId", "medicineId", "quantity")
                missing = [k for k in required if k not in body]
                if missing:
                    return self._send_json(400, {"error": f"Missing required fields: {', '.join(missing)}"})
                return self._execute(
                    201,
                    service.reserve_medicine,
                    body["patientId"],
                    body["branchId"],
                    body["medicineId"],
                    body["quantity"],
                )

            match = RESERVATION_ACTION_RE.match(parsed.path)
            if match:
                body = self._read_json()
                if body is None:
                    return self._send_json(400, {"error": "Invalid JSON body"})
                reservation_id = int(match.group(1))
                event = ACTION_TO_EVENT[match.group(2)]
                pharmacist_id = body.get("pharmacistId")
                return self._execute(
                    200,
                    service.apply_event,
                    reservation_id,
                    event,
                    pharmacist_id,
                )

            self._send_json(404, {"error": "Route not found"})

        def _execute(self, ok_status: int, fn: Any, *args: Any) -> None:
            try:
                result = fn(*args)
            except ValidationError as exc:
                self._send_json(400, {"error": str(exc), **exc.payload})
            except ConflictError as exc:
                self._send_json(409, {"error": str(exc), **exc.payload})
            except ResourceNotFoundError as exc:
                self._send_json(404, {"error": str(exc)})
            else:
                self._send_json(ok_status, result)

        def _read_json(self) -> dict[str, Any] | None:
            length = int(self.headers.get("Content-Length", "0"))
            if length == 0:
                return {}
            raw = self.rfile.read(length)
            try:
                parsed = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return None
            return parsed if isinstance(parsed, dict) else None

        def _send_json(self, status: int, body: Any) -> None:
            encoded = json.dumps(body, ensure_ascii=False, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            pass

    return PharmacyRequestHandler


def create_server(db_path: str | Path = "pharmacy.db", port: int = 8080, seed: bool = True) -> HTTPServer:
    db = open_db(db_path=db_path, seed=seed)
    service = ReservationService(db, SmsGatewayStub())
    server = HTTPServer(("127.0.0.1", port), make_handler(service))
    server.db = db  # type: ignore[attr-defined]
    server.service = service  # type: ignore[attr-defined]
    return server


if __name__ == "__main__":
    httpd = create_server(db_path="pharmacy.db", port=8080, seed=True)
    print("Pharmacy Reservation API running on http://127.0.0.1:8080/medicines (Ctrl+C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        httpd.db.close()  # type: ignore[attr-defined]
