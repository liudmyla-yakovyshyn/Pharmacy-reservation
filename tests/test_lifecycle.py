"""Unit tests for the Reservation state machine (docs/3-behavior/README.md)."""
from __future__ import annotations

import unittest

from src.lifecycle import (
    ALL_EVENTS,
    ALL_STATUSES,
    RESERVATION_TRANSITIONS,
    InvalidTransitionError,
    next_reservation_status,
)


class ReservationLifecycleTests(unittest.TestCase):
    def test_all_diagram_transitions_are_allowed(self) -> None:
        self.assertEqual(next_reservation_status("Requested", "markReady"), "Ready")
        self.assertEqual(next_reservation_status("Requested", "cancel"), "Cancelled")
        self.assertEqual(next_reservation_status("Ready", "completePickup"), "PickedUp")
        self.assertEqual(next_reservation_status("Ready", "cancel"), "Cancelled")  # finding F1
        self.assertEqual(next_reservation_status("Ready", "expire"), "Expired")

    def test_state_event_table_reject_and_na_cells_raise(self) -> None:
        self.assertEqual(len(RESERVATION_TRANSITIONS), 5)
        for status in ALL_STATUSES:
            for event in ALL_EVENTS:
                if (status, event) not in RESERVATION_TRANSITIONS:
                    with self.subTest(status=status, event=event):
                        with self.assertRaises(InvalidTransitionError):
                            next_reservation_status(status, event)

    def test_finding_f2_cancelled_cannot_be_marked_ready(self) -> None:
        with self.assertRaises(InvalidTransitionError):
            next_reservation_status("Cancelled", "markReady")

    def test_finding_f3_expired_cannot_complete_pickup(self) -> None:
        with self.assertRaises(InvalidTransitionError):
            next_reservation_status("Expired", "completePickup")


if __name__ == "__main__":
    unittest.main()
