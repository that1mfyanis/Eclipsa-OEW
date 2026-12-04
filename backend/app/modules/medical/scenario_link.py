"""M22 as an M11 scenario consumer: validation ids for M22 event types and replanning of linked
assessments after each live injection (see ``app.modules.scenarios.extensions``)."""

from __future__ import annotations

from typing import Any, Callable, Optional


class MedicalScenarioConsumer:
    name = "M22"

    def __init__(self, service_provider: Callable[[], Any]):
        self._svc = service_provider

    def entity_ids(self) -> dict[str, set[str]]:
        return self._svc().entity_ids()

    def on_published(self, store, scenario_id: str, record) -> Optional[dict[str, Any]]:
        return self._svc().on_scenario_event(scenario_id, record)
