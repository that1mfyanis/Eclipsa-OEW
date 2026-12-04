"""Open-Meteo forecast adapter (https://open-meteo.com/en/docs): an alternative weather provider.

A *snapshot* is a frozen set of hourly 10 m wind, wind direction and gust series
for a list of points, fetched once (or imported from saved raw responses) and
never refreshed in place, so every result computed from it is reproducible.

Request: ``/v1/forecast?latitude=..&longitude=..&hourly=wind_speed_10m,
wind_direction_10m,wind_gusts_10m&wind_speed_unit=ms&timeformat=unixtime
&timezone=GMT&start_date=..&end_date=..`` (several points in one request).

Rules
-----
* Values are numerical weather-model output, not observations: classified FORECAST.
* Units are checked against ``hourly_units``; an unexpected unit is rejected, never converted by guess.
* A null speed or direction leaves that hour missing; a null gust stays ``None``.
* Distances use the model grid point Open-Meteo returns, not the requested point.
* Lookup = nearest point, then the latest hour with ``valid_at <= as_of`` (no future leakage).
* Only coordinates and dates are sent; no user data. Network access happens only
  when a snapshot is explicitly requested.
"""

from __future__ import annotations

import bisect
import hashlib
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from typing import Any, Callable, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.core.contracts import DataClassification, Provenance, WeatherSnapshot
from app.core.geo import geodesic
from app.core.units import deg_to_rad

from .sampler import NOMINAL_STEP_S, wind_vector

DEFAULT_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY = ("wind_speed_10m", "wind_direction_10m", "wind_gusts_10m")
EXPECTED_UNITS = {"wind_speed_10m": {"m/s"}, "wind_direction_10m": {"°"}, "wind_gusts_10m": {"m/s"}}
MAX_POINTS = 50
SOURCE = "open-meteo:forecast-api"

Fetcher = Callable[[str, dict, float], Any]     # (url, params, timeout_s) -> parsed JSON


class OpenMeteoError(Exception):
    def __init__(self, status: int, code: str, message: str, details: Any = None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


class Point(BaseModel):
    model_config = ConfigDict(extra="forbid")
    point_id: str = Field(pattern=r"^[A-Za-z0-9_.:\-]{1,64}$")
    lon: float = Field(ge=-180, le=180)
    lat: float = Field(ge=-90, le=90)


class PointSeries(BaseModel):
    point_id: str
    query_lon: float
    query_lat: float
    model_lon: float
    model_lat: float
    elevation_m: Optional[float] = None
    times: list[datetime]
    wind_speed_ms: list[Optional[float]]
    wind_from_deg: list[Optional[float]]
    gust_ms: list[Optional[float]]
    usable_hours: int
    missing_hours: int
    gust_missing_hours: int


class OpenMeteoSnapshot(BaseModel):
    snapshot_id: str
    mode: str                                   # FETCHED | IMPORTED
    source: str = SOURCE
    source_url: str
    request_params: dict[str, str]
    start_date: date
    end_date: date
    fetched_at: Optional[datetime] = None       # wall-clock time of the fetch (None when imported)
    response_sha256: str
    points: list[PointSeries]
    raw_responses: list[dict]
    data_classification: DataClassification = DataClassification.FORECAST
    quality_flags: list[str] = Field(default_factory=lambda: [
        "WEATHER_NUMERICAL_MODEL_OUTPUT_NOT_OBSERVATION", "WEATHER_WIND_10M_ABOVE_GROUND",
        "WEATHER_POINT_SAMPLES_NOT_A_FIELD"])

    def summary(self) -> dict:
        d = self.model_dump(mode="json", exclude={"raw_responses"})
        for p in d["points"]:
            for k in ("times", "wind_speed_ms", "wind_from_deg", "gust_ms"):
                p.pop(k)
        return d


def request_params(points: list[Point], start: date, end: date) -> dict[str, str]:
    return {"latitude": ",".join(f"{p.lat:.4f}" for p in points),
            "longitude": ",".join(f"{p.lon:.4f}" for p in points),
            "hourly": ",".join(HOURLY), "wind_speed_unit": "ms", "timeformat": "unixtime", "timezone": "GMT",
            "start_date": start.isoformat(), "end_date": end.isoformat()}


def http_fetch(url: str, params: dict, timeout_s: float) -> Any:
    full = f"{url}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(full, headers={"User-Agent": "oew-backend/0.1", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as exc:
        body = exc.read()[:500].decode("utf-8", "replace")
        raise OpenMeteoError(502, "OPEN_METEO_REQUEST_REJECTED", f"Open-Meteo returned HTTP {exc.code}",
                             {"http_status": exc.code, "body": body})
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise OpenMeteoError(502, "OPEN_METEO_UNAVAILABLE", f"Open-Meteo request failed: {exc}")


def _num(v) -> Optional[float]:
    return None if v is None else float(v)


def parse_point(point: Point, payload: dict) -> PointSeries:
    if not isinstance(payload, dict) or payload.get("error"):
        raise OpenMeteoError(502, "OPEN_METEO_RESPONSE_INVALID", "error or non-object response",
                             {"point_id": point.point_id, "reason": (payload or {}).get("reason")
                              if isinstance(payload, dict) else None})
    hourly, units = payload.get("hourly"), payload.get("hourly_units") or {}
    if not isinstance(hourly, dict) or not isinstance(hourly.get("time"), list):
        raise OpenMeteoError(502, "OPEN_METEO_RESPONSE_INVALID", "missing hourly.time", {"point_id": point.point_id})
    for var, ok in EXPECTED_UNITS.items():
        if var not in hourly or units.get(var) not in ok:
            raise OpenMeteoError(502, "OPEN_METEO_UNEXPECTED_UNITS", f"{var}: unit {units.get(var)!r} not in {sorted(ok)}",
                                 {"point_id": point.point_id, "variable": var})
    if units.get("time") not in (None, "unixtime"):
        raise OpenMeteoError(502, "OPEN_METEO_UNEXPECTED_UNITS", f"time unit {units.get('time')!r}",
                             {"point_id": point.point_id})
    n = len(hourly["time"])
    if any(len(hourly[v]) != n for v in HOURLY):
        raise OpenMeteoError(502, "OPEN_METEO_RESPONSE_INVALID", "hourly arrays differ in length",
                             {"point_id": point.point_id})
    times = [datetime.fromtimestamp(int(t), tz=timezone.utc) for t in hourly["time"]]
    spd = [_num(v) for v in hourly["wind_speed_10m"]]
    frm = [_num(v) for v in hourly["wind_direction_10m"]]
    gst = [_num(v) for v in hourly["wind_gusts_10m"]]
    usable = sum(s is not None and d is not None for s, d in zip(spd, frm))
    return PointSeries(point_id=point.point_id, query_lon=point.lon, query_lat=point.lat,
                       model_lon=float(payload.get("longitude", point.lon)),
                       model_lat=float(payload.get("latitude", point.lat)),
                       elevation_m=_num(payload.get("elevation")), times=times, wind_speed_ms=spd, wind_from_deg=frm,
                       gust_ms=gst, usable_hours=usable, missing_hours=n - usable,
                       gust_missing_hours=sum(g is None for g in gst))


def build_snapshot(points: list[Point], start: date, end: date, *, responses: Optional[list] = None,
                   fetcher: Optional[Fetcher] = None, url: str = DEFAULT_URL, timeout_s: float = 20.0,
                   now: Optional[datetime] = None) -> OpenMeteoSnapshot:
    """Fetch (``responses`` None) or import raw Open-Meteo responses into a frozen snapshot."""
    if not points:
        raise OpenMeteoError(422, "NO_POINTS", "at least one point is required")
    if len(points) > MAX_POINTS:
        raise OpenMeteoError(422, "TOO_MANY_POINTS", f"at most {MAX_POINTS} points", {"points": len(points)})
    if len({p.point_id for p in points}) != len(points):
        raise OpenMeteoError(422, "DUPLICATE_POINT_ID", "point ids must be unique")
    if end < start:
        raise OpenMeteoError(422, "INVALID_DATE_RANGE", "end_date is before start_date")
    params = request_params(points, start, end)
    mode = "IMPORTED"
    if responses is None:
        data = (fetcher or http_fetch)(url, params, timeout_s)
        responses = data if isinstance(data, list) else [data]
        mode = "FETCHED"
    if not isinstance(responses, list) or len(responses) != len(points):
        raise OpenMeteoError(502 if mode == "FETCHED" else 422, "OPEN_METEO_RESPONSE_INVALID",
                             "one response per point is required, in point order",
                             {"points": len(points), "responses": len(responses) if isinstance(responses, list) else None})
    series = [parse_point(p, r) for p, r in zip(points, responses)]
    blob = json.dumps({"params": params, "points": [p.model_dump() for p in points], "responses": responses},
                      sort_keys=True).encode()
    sha = hashlib.sha256(blob).hexdigest()
    return OpenMeteoSnapshot(snapshot_id=f"OM-{sha[:12]}", mode=mode, source_url=url, request_params=params,
                             start_date=start, end_date=end,
                             fetched_at=(now or datetime.now(timezone.utc)) if mode == "FETCHED" else None,
                             response_sha256=sha, points=series, raw_responses=responses)


class OpenMeteoWeather:
    """WeatherProvider over a frozen snapshot (same call signature as ``GridWeather``)."""

    def __init__(self, snapshot: OpenMeteoSnapshot):
        self.snapshot = snapshot
        self.series = {p.point_id: p for p in snapshot.points}
        self.locations = {p.point_id: (p.model_lon, p.model_lat) for p in snapshot.points}
        self.usable = {pid: [i for i, (s, d) in enumerate(zip(p.wind_speed_ms, p.wind_from_deg))
                             if s is not None and d is not None] for pid, p in self.series.items()}
        self.times = {pid: [self.series[pid].times[i] for i in idx] for pid, idx in self.usable.items()}

    def nearest(self, lon: float, lat: float) -> tuple[str, float]:
        best = min((geodesic(lon, lat, glon, glat)[0], pid) for pid, (glon, glat) in self.locations.items())
        return best[1], best[0]

    def sample(self, lon: float, lat: float, as_of: datetime) -> Optional[WeatherSnapshot]:
        pid, dist = self.nearest(lon, lat)
        k = bisect.bisect_right(self.times[pid], as_of) - 1
        if k < 0:
            return None      # no usable hour at or before as_of: never use a later value
        p = self.series[pid]
        i = self.usable[pid][k]
        speed, frm_deg, gust = p.wind_speed_ms[i], p.wind_from_deg[i], p.gust_ms[i]
        frm = deg_to_rad(frm_deg)
        u, v = wind_vector(speed, frm)
        age = (as_of - p.times[i]).total_seconds()
        flags = ["WEATHER_NEAREST_OPEN_METEO_POINT", "WEATHER_NUMERICAL_MODEL_OUTPUT_NOT_OBSERVATION",
                 "WEATHER_WIND_10M_ABOVE_GROUND", "WEATHER_WIND_FROM_CONVENTION"]
        flags.append("GUST_FROM_WEATHER_MODEL" if gust is not None else "GUST_OBSERVATION_UNAVAILABLE")
        if age > NOMINAL_STEP_S:
            flags.append("WEATHER_HOURLY_GAP_AT_POINT")
        return WeatherSnapshot(
            grid_id=f"open-meteo:{pid}", grid_lon=p.model_lon, grid_lat=p.model_lat, query_lon=lon, query_lat=lat,
            valid_at=p.times[i], as_of=as_of, age_s=age, distance_m=dist, wind_speed_ms=speed, wind_from_rad=frm,
            u_ms=u, v_ms=v, gust_ms=gust, source_wind_speed_kmh=None, source_wind_from_deg=frm_deg,
            data_classification=DataClassification.FORECAST,
            provenance=Provenance(source=SOURCE, inputs=[f"weather-snapshot:{self.snapshot.snapshot_id}"],
                                  detail={"snapshot_id": self.snapshot.snapshot_id, "point_id": pid,
                                          "mode": self.snapshot.mode, "response_sha256": self.snapshot.response_sha256,
                                          "fetched_at": self.snapshot.fetched_at.isoformat()
                                          if self.snapshot.fetched_at else None}),
            quality_flags=flags,
        )

    __call__ = sample
