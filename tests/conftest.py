from __future__ import annotations

from datetime import UTC, datetime

import pytest

from p2p3.config import Settings, SpreadSettings
from p2p3.schemas import IncidentCreate
from p2p3.service import P2P3Service


@pytest.fixture
def settings(tmp_path):
    value = Settings(database_path=tmp_path / "p2p3.sqlite3")
    value.spread = SpreadSettings(cell_size_m=150, step_minutes=10, max_horizon_minutes=360)
    return value


@pytest.fixture
def service(settings):
    return P2P3Service(settings)


@pytest.fixture
def incident(service):
    created = service.create_incident(IncidentCreate(
        id="INC-1",
        observed_at=datetime(2026, 12, 4, 10, tzinfo=UTC),
        source="test",
        observed_geometry={
            "type": "Polygon",
            "coordinates": [[[4.299, 36.699], [4.301, 36.699], [4.301, 36.701], [4.299, 36.701], [4.299, 36.699]]],
        },
    ))
    return created

