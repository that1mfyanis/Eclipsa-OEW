"""Scenario consumers outside M8-M10 (currently M22, medical response).

A consumer is attached to one ``ScenarioStore`` instance (``store.consumers[name] = consumer``) and offers:

* ``entity_ids() -> dict[str, set[str]]``: ids its event types may refer to (``road_segment_ids``,
  ``hospital_ids``, ``incident_ids``), used when events are validated;
* ``on_published(store, scenario_id, record) -> Optional[dict]``: called after a live injection has been
  published (never during replay or import). It cannot change the published revision or its hash.

``STORE_HOOKS`` are called by the API when it creates its scenario store, so a consumer module can attach
itself without the scenario package importing it. Stores built elsewhere (tests, tools) have no consumers.
"""

from __future__ import annotations

from typing import Callable

STORE_HOOKS: list[Callable] = []


def register_store_hook(hook: Callable) -> None:
    if hook not in STORE_HOOKS:
        STORE_HOOKS.append(hook)


def attach(store) -> None:
    for hook in list(STORE_HOOKS):
        hook(store)
