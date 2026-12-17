"""Reservation life-cycle state machine.

This module is the single place that decides whether an event is permitted
in a given ReservationStatus, matching docs/3-behavior/README.md.
"""
from __future__ import annotations

from datetime import timedelta

ACTIVE_STATUSES = ("Requested", "Ready")
ALL_STATUSES = ("Requested", "Ready", "PickedUp", "Cancelled", "Expired")
ALL_EVENTS = ("markReady", "completePickup", "cancel", "expire")

# Time event after(24 hours) on Ready reservations (BR-4)
HOLD_DURATION = timedelta(hours=24)

# Allowed (current_status, event) -> next_status pairs.
# Every pair not listed here corresponds to a 'reject' or 'n/a' cell in the state-event table.
RESERVATION_TRANSITIONS: dict[tuple[str, str], str] = {
    ("Requested", "markReady"): "Ready",       # guard: [branch stock covers Ready + this] (BR-3)
    ("Requested", "cancel"): "Cancelled",
    ("Ready", "completePickup"): "PickedUp",
    ("Ready", "cancel"): "Cancelled",          # finding F1 (BR-5)
    ("Ready", "expire"): "Expired",            # time event after(24 hours) (BR-4)
}


class InvalidTransitionError(Exception):
    """Raised when an event is not permitted in the reservation's current status."""


def next_reservation_status(current_status: str, event: str) -> str:
    """Return the next status for (current_status, event) or raise InvalidTransitionError."""
    target = RESERVATION_TRANSITIONS.get((current_status, event))
    if target is None:
        raise InvalidTransitionError(
            f"Event '{event}' is not allowed when reservation status is '{current_status}'"
        )
    return target
