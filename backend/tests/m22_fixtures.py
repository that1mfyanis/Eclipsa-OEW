"""Builders shared by the M22 tests: SYNTHETIC geometry in metres around the M22 demo anchor.

Everything here is test data. Positions are metres (x east, y north) converted with the same local metric
projection as the M22 demo world; forecasts are explicit SYNTHETIC steps (no model run) unless a test
runs the P2 engine itself.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from shapely.geometry import box

from app.modules.medical import synthetic as syn
from app.modules.medical.config import MedicalResponseConfig
from app.modules.medical.contracts import Endpoint, RecordClass
from app.modules.medical.forecast import ForecastInputs, ForecastService
from app.modules.medical.road_fire_exposure_analyzer import ForecastView, RoadFireExposureAnalyzer
from app.modules.medical.roads import load_network_geojson
from app.modules.medical.route_validation import SegmentResolver

T0 = syn.T0
FIRE = (-200.0, -150.0, 200.0, 150.0)
MIN = timedelta(minutes=1)


def lonlat(x: float, y: float) -> list[float]:
    return list(syn.lonlat(x, y))


def polygon(b: tuple[float, float, float, float]) -> dict:
    g = syn.metric().to_lonlat(box(*b))
    return {"type": "Polygon", "coordinates": [[[round(x, 7), round(y, 7)] for x, y in g.exterior.coords]]}


def network_fc(roads: list[tuple[str, list[tuple[float, float]], dict]], *, classification: str = "SYNTHETIC",
               network_id: str = "m22-test-net", source: str = "m22-test") -> dict:
    feats = [{"type": "Feature", "geometry": {"type": "LineString", "coordinates": [lonlat(*p) for p in pts]},
              "properties": {"segment_id": sid, **props}} for sid, pts, props in roads]
    return {"type": "FeatureCollection", "features": feats,
            "metadata": {"data_classification": classification, "network_id": network_id, "source": source}}


def network(roads, **kw):
    return load_network_geojson(network_fc(roads, **kw))


def synthetic_forecast(steps: list[tuple[int, tuple, Optional[tuple]]], *, basis: datetime = T0,
                       observed: tuple = FIRE, as_of: Optional[datetime] = None, scenario_id: str = "test"):
    """ForecastResult from explicit SYNTHETIC steps [(minutes, central box, envelope box or None)]."""
    inp = ForecastInputs(
        incident_id="M22-TEST-FIRE", scenario_id=scenario_id, geometry=polygon(observed),
        geometry_classification="SYNTHETIC", geometry_source="test", basis_time=basis,
        horizon_minutes=max(h for h, _, _ in steps),
        synthetic_steps=[{"horizon_minutes": h, "geometry": polygon(c),
                          **({"envelope_geometry": polygon(e)} if e else {})} for h, c, e in steps],
        synthetic_event_id="EVT-TEST", synthetic_basis_time=basis)
    return ForecastService(None).forecast(inp, as_of=as_of or basis, max_input_age_s=10800)


def view(result, *, observed: tuple = FIRE, buffer_m: float = 0.0, basis: datetime = T0) -> ForecastView:
    return ForecastView(syn.metric(), polygon(observed), buffer_m, basis, result)


def resolver(net, v: ForecastView, overlay: Optional[dict] = None, cfg: Optional[MedicalResponseConfig] = None):
    cfg = cfg or MedicalResponseConfig()
    an = RoadFireExposureAnalyzer(net, v, overlay) if net is not None else None
    return SegmentResolver(v, an, cfg, RecordClass.SYNTHETIC), an


def node(net, x: float, y: float) -> str:
    lon, lat = syn.lonlat(x, y)
    snap = net.nearest_node(lon, lat, 5.0)
    assert snap is not None, f"no network node at ({x}, {y})"
    return snap[0]


def endpoint(kind: str, ref: str, net, x: float, y: float) -> Endpoint:
    lon, lat = syn.lonlat(x, y)
    return Endpoint(kind=kind, ref_id=ref, lon=lon, lat=lat, node_id=node(net, x, y) if net is not None else None)
