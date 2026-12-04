from __future__ import annotations

import logging
from typing import Protocol

from .database import Database
from .schemas import utc_now


class NotificationAdapter(Protocol):
    def send(self, alert_id: str, message: str) -> str: ...


class SimulatedLogNotificationAdapter:
    """Records and logs a simulation; it never claims external delivery."""

    def __init__(self, database: Database):
        self.database = database
        self.logger = logging.getLogger("p2p3.notifications")

    def send(self, alert_id: str, message: str) -> str:
        status = "SIMULATED"
        self.logger.info("Simulated notification alert=%s message=%s", alert_id, message)
        self.database.execute(
            "INSERT INTO notification_attempts(alert_id,channel,status,detail,attempted_at) VALUES (?,?,?,?,?)",
            (alert_id, "log", status, message, utc_now().isoformat()),
        )
        return status


class AlertmanagerAdapter:
    """Future adapter boundary; intentionally not configured in this primitive."""

    def send(self, alert_id: str, message: str) -> str:
        raise NotImplementedError("Alertmanager delivery is not configured; use the simulated log adapter")

