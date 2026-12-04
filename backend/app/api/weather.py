"""Weather sources: the baseline B grid (default) or a frozen Open-Meteo snapshot.

``POST /api/v1/weather/open-meteo/snapshots`` fetches once (network) or imports saved
raw responses (no network) and returns a ``snapshot_id``. Pass it as
``weather_snapshot_id`` to the feasibility, reachability, coverage and mission
endpoints; without it they use the baseline grid exactly as before. Snapshots live
in process memory; ``GET .../snapshots/{id}?include_raw=true`` returns the raw
responses so the same snapshot can be imported again later.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Optional

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from shapely.geometry import shape

from app.core.contracts import WeatherSnapshot
from app.modules.weather import open_meteo as om

from .errors import ApiError
from .state import get_state

router = APIRouter(prefix="/api/v1/weather", tags=["weather"])

SNAPSHOTS: dict[str, om.OpenMeteoSnapshot] = {}
_PROVIDERS: dict[str, om.OpenMeteoWeather] = {}
FETCHER: Optional[om.Fetcher] = None          # tests may install a fake; None = real HTTP
OPEN_METEO_URL = om.DEFAULT_URL


def resolve_weather(snapshot_id: Optional[str]):
    """Weather provider for a request: the baseline grid, or the named Open-Meteo snapshot."""
    if snapshot_id is None:
        return get_state().weather
    p = _PROVIDERS.get(snapshot_id)
    if p is None:
        raise ApiError(404, "WEATHER_SNAPSHOT_NOT_FOUND", f"unknown weather snapshot {snapshot_id}",
                       {"weather_snapshot_id": snapshot_id})
    return p


class Lattice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bbox: tuple[float, float, float, float] = Field(description="[min_lon, min_lat, max_lon, max_lat]")
    spacing_deg: float = Field(ge=0.05, le=5)


class SnapshotRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    points: list[om.Point] = Field(default_factory=list)
    include_depots: bool = True
    include_incidents: bool = True
    lattice: Optional[Lattice] = None
    start_date: Optional[date] = Field(default=None, description="default: baseline as_of date minus 1 day")
    end_date: Optional[date] = Field(default=None, description="default: baseline as_of date")
    responses: Optional[list[dict[str, Any]]] = Field(
        default=None, description="raw Open-Meteo responses in point order: import without network")


class SampleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)
    as_of: Optional[datetime] = None
    weather_snapshot_id: Optional[str] = None


def _points(req: SnapshotRequest) -> list[om.Point]:
    st = get_state()
    pts = list(req.points)
    if req.include_depots:
        pts += [om.Point(point_id=f"depot:{d.depot_id}", lon=d.lon, lat=d.lat) for d in st.depots]
    if req.include_incidents:
        for iid in sorted(st.incidents):
            c = shape(st.incidents[iid]["geometry"]).centroid
            pts.append(om.Point(point_id=f"incident:{iid}", lon=round(c.x, 4), lat=round(c.y, 4)))
    if req.lattice is not None:
        x0, y0, x1, y1 = req.lattice.bbox
        if not (x0 < x1 and y0 < y1):
            raise ApiError(422, "INVALID_BBOX", "bbox must be [min_lon, min_lat, max_lon, max_lat]")
        s = req.lattice.spacing_deg
        nx, ny = int((x1 - x0) / s) + 1, int((y1 - y0) / s) + 1
        if nx * ny > om.MAX_POINTS:
            raise ApiError(422, "TOO_MANY_POINTS", f"lattice has {nx * ny} points (max {om.MAX_POINTS})")
        pts += [om.Point(point_id=f"lattice:{i}:{j}", lon=round(x0 + i * s, 4), lat=round(y0 + j * s, 4))
                for j in range(ny) for i in range(nx)]
    return pts


def _register(snap: om.OpenMeteoSnapshot):
    SNAPSHOTS[snap.snapshot_id] = snap
    _PROVIDERS[snap.snapshot_id] = om.OpenMeteoWeather(snap)


@router.post("/open-meteo/snapshots")
def create_snapshot(req: SnapshotRequest):
    st = get_state()
    end = req.end_date or st.baseline.as_of.date()
    start = req.start_date or (end - timedelta(days=1))
    try:
        snap = om.build_snapshot(_points(req), start, end, responses=req.responses, fetcher=FETCHER,
                                 url=OPEN_METEO_URL)
    except om.OpenMeteoError as exc:
        raise ApiError(exc.status, exc.code, exc.message, exc.details)
    existing = SNAPSHOTS.get(snap.snapshot_id)
    if existing is None:            # identical request + identical data -> identical id (idempotent)
        _register(snap)
    return (existing or snap).summary()


@router.get("/snapshots", response_model=list[dict])
def list_snapshots():
    return [{"snapshot_id": k, "mode": s.mode, "start_date": s.start_date.isoformat(),
             "end_date": s.end_date.isoformat(), "points": len(s.points),
             "data_classification": s.data_classification.value} for k, s in sorted(SNAPSHOTS.items())]


@router.get("/snapshots/{snapshot_id}")
def get_snapshot(snapshot_id: str, include_raw: bool = False, include_series: bool = False):
    s = SNAPSHOTS.get(snapshot_id)
    if s is None:
        raise ApiError(404, "WEATHER_SNAPSHOT_NOT_FOUND", f"unknown weather snapshot {snapshot_id}")
    out = s.summary()
    if include_series:
        out["points"] = [p.model_dump(mode="json") for p in s.points]
    if include_raw:
        out["raw_responses"] = s.raw_responses
    return out


@router.post("/sample", response_model=Optional[WeatherSnapshot])
def sample(req: SampleRequest):
    """The wind sample M8 would use at one point (None when no value at or before as_of)."""
    return resolve_weather(req.weather_snapshot_id)(req.lon, req.lat, req.as_of or get_state().baseline.as_of)
