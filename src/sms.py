"""Simulated SMS Gateway adapter for Lab 5."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


class SmsDeliveryError(Exception):
    """Raised when the simulated SMS Gateway cannot deliver a message."""


@dataclass(frozen=True)
class SmsMessage:
    phone: str
    body: str
    created_at: str


class SmsGatewayStub:
    """In-memory stand-in for the external SMS Gateway."""

    def __init__(self, fail_delivery: bool = False) -> None:
        self.fail_delivery = fail_delivery
        self.sent: list[SmsMessage] = []
        self.failed_retries: list[SmsMessage] = []

    def send(self, phone: str, body: str, now: datetime) -> SmsMessage:
        message = SmsMessage(phone=phone, body=body, created_at=now.isoformat())
        if self.fail_delivery:
            self.failed_retries.append(message)
            raise SmsDeliveryError("SMS Gateway unavailable")
        self.sent.append(message)
        return message
