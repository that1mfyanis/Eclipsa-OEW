"""M22 road network: typed segments, a node graph and spatial indexes.

Provider: a GeoJSON FeatureCollection with either OEW properties (``segment_id``, ``speed_kmh``, ``oneway``,
``restrictions``, ``closure_status`` ...) or OpenStreetMap tags (``highway``, ``maxspeed``, ``oneway``,
``access`` ...), e.g. an Overpass export. The collection must declare ``metadata.data_classification``
(``REAL`` or ``SYNTHETIC``); a file without it is rejected rather than guessed. REAL and SYNTHETIC networks
are never merged.

* Lines are split where they share a vertex with another line (OSM ways are not split at junctions), and
  node ids come from the rounded coordinates, so segments connect exactly when they share a vertex.
* Lengths are geodesic (WGS84). Speeds come only from the data (OEW ``speed_kmh`` or OSM ``maxspeed``); no
  speed is assumed from the road class, so a segment without one has an unknown travel time.
* Segments whose data restrict motor-vehicle access are kept (and reported) but not used for routing;
  emergency-vehicle exemptions are not modeled.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import numpy as np
import shapely
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

from app.core.geo import GEOD, LocalMetric

from .contracts import RecordClass, RoadSegment

NON_MOTOR_HIGHWAY = {"footway", "path", "cycleway", "bridleway", "steps", "pedestrian", "corridor", "proposed",
                     "construction", "platform", "elevator", "bus_guideway", "raceway", "abandoned", "razed",
                     "via_ferrata", "busway"}
SEGMENT_ID = re.compile(r"^[A-Za-z0-9_.:/#\-]{1,128}$")
_MAXSPEED = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(mph|km/h|kmh|kph)?\s*$", re.I)


class RoadDataError(ValueError):
    """A road dataset or feature that cannot be used as given."""


def node_key(lon: float, lat: float) -> str:
    return f"N{lon:.6f}:{lat:.6f}"


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def parse_maxspeed(value: Any) -> Optional[float]:
    """OSM ``maxspeed`` in km/h (``"50"``, ``"30 mph"``); implicit or symbolic values (``"none"``,
    ``"walk"``, ``"DZ:urban"``) are unknown, not translated into a number."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(value) and value > 0 else None
    m = _MAXSPEED.match(str(value).split(";")[0])
    if not m:
        return None
    v = float(m.group(1))
    if v <= 0:
        return None
    return v * 1.609344 if (m.group(2) or "").lower() == "mph" else v


def _flag(value: Any) -> Optional[bool]:
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in ("", "no", "false", "0"):
        return False
    return True


def _osm_access(props: dict) -> list[str]:
    """Most specific access tag wins (motorcar > motor_vehicle > vehicle > access), as in OSM."""
    for key in ("motorcar", "motor_vehicle", "vehicle", "access"):
        if key in props and props[key] is not None:
            val = str(props[key]).strip().lower()
            break
    else:
        return []
    if val == "no":
        return ["NO_MOTOR_VEHICLE"]
    if val == "private":
        return ["PRIVATE_ACCESS"]
    if val in ("agricultural", "forestry", "delivery", "customers", "permit", "military"):
        return [f"RESTRICTED_ACCESS:{val}"]
    return []


def _clean(coords: Any) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for c in coords or []:
        if not isinstance(c, (list, tuple)) or len(c) < 2:
            raise RoadDataError("COORDINATE_MALFORMED")
        lon, lat = _num(c[0]), _num(c[1])
        if lon is None or lat is None or not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise RoadDataError("COORDINATE_OUT_OF_RANGE")
        pt = (lon, lat)
        if not out or node_key(*out[-1]) != node_key(*pt):
            out.append(pt)
    if len(out) < 2:
        raise RoadDataError("LINE_HAS_FEWER_THAN_TWO_DISTINCT_POINTS")
    return out


def _parts(geometry: Any) -> list[Any]:
    t = (geometry or {}).get("type")
    if t == "LineString":
        return [geometry.get("coordinates")]
    if t == "MultiLineString":
        return list(geometry.get("coordinates") or [])
    raise RoadDataError(f"GEOMETRY_NOT_LINEAR:{t}")


def _split(coords: list[tuple[float, float]], counts: Counter) -> list[list[tuple[float, float]]]:
    pieces, cur = [], [coords[0]]
    for c in coords[1:-1]:
        cur.append(c)
        if counts[node_key(*c)] > 1:
            pieces.append(cur)
            cur = [c]
    cur.append(coords[-1])
    pieces.append(cur)
    return pieces


def _datetime(v: Any) -> Optional[datetime]:
    if v is None:
        return None
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else None


def _segment(sid: str, rid: str, props: dict, coords: list[tuple[float, float]], osm: bool,
             cls: RecordClass, source: str) -> RoadSegment:
    restrictions: list[str] = []
    closure_status = closure_source = None
    closure_verified = False
    if osm:
        road_class = str(props.get("highway"))
        speed = parse_maxspeed(props.get("maxspeed"))
        speed_source = "osm:maxspeed" if speed is not None else None
        tag = str(props.get("oneway", "")).strip().lower()
        if tag in ("-1", "reverse"):
            coords, oneway = coords[::-1], True
        elif tag in ("yes", "true", "1"):
            oneway = True
        elif tag in ("no", "false", "0"):
            oneway = False
        elif tag == "":
            oneway = (str(props.get("junction", "")).lower() in ("roundabout", "circular")
                      or road_class == "motorway")
        else:     # reversible / alternating / conditional: direction depends on time, not modeled
            oneway = False
            restrictions.append("ONEWAY_CONDITIONAL")
        restrictions += _osm_access(props)
        name, surface = props.get("name"), props.get("surface")
        bridge, tunnel = _flag(props.get("bridge")), _flag(props.get("tunnel"))
        last_updated = _datetime(props.get("@timestamp") or props.get("timestamp"))
    else:
        road_class, name, surface = props.get("road_class"), props.get("name"), props.get("surface")
        speed = _num(props.get("speed_kmh"))
        if speed is not None and speed <= 0:
            raise RoadDataError("SPEED_NOT_POSITIVE")
        speed_source = (props.get("speed_source") or "dataset:speed_kmh") if speed is not None else None
        oneway = bool(_flag(props.get("oneway")) or False)
        restrictions = [str(r) for r in (props.get("restrictions") or [])]
        bridge, tunnel = _flag(props.get("bridge")), _flag(props.get("tunnel"))
        last_updated = _datetime(props.get("last_updated"))
        if props.get("closure_status") is not None:
            closure_status = str(props["closure_status"]).upper()
            if closure_status not in ("CLOSED", "DAMAGED"):
                raise RoadDataError(f"CLOSURE_STATUS_INVALID:{props['closure_status']}")
            closure_source = props.get("closure_source")
            closure_verified = bool(props.get("closure_verified", False))
    from_node, to_node = node_key(*coords[0]), node_key(*coords[-1])
    if from_node == to_node:
        raise RoadDataError("SELF_LOOP_SEGMENT")
    length = abs(float(GEOD.line_length([c[0] for c in coords], [c[1] for c in coords])))
    if length <= 0:
        raise RoadDataError("ZERO_LENGTH")
    return RoadSegment(segment_id=sid, from_node=from_node, to_node=to_node,
                       geometry={"type": "LineString", "coordinates": [[c[0], c[1]] for c in coords]},
                       length_m=round(length, 3), road_class=road_class, name=name, surface=surface, bridge=bridge,
                       tunnel=tunnel, oneway=oneway, restrictions=restrictions, speed_kmh=speed,
                       speed_source=speed_source, source=source, source_record_id=rid, last_updated=last_updated,
                       record_classification=cls, closure_status=closure_status, closure_source=closure_source,
                       closure_verified=closure_verified)


class RoadNetwork:
    """Immutable road graph. ``revision`` is a content hash of every segment."""

    def __init__(self, *, network_id: str, classification: RecordClass, source: str,
                 segments: list[RoadSegment], report: Optional[dict] = None, attribution: Optional[str] = None):
        segs = sorted(segments, key=lambda s: s.segment_id)
        self.network_id, self.classification, self.source = network_id, RecordClass(classification), source
        self.attribution = attribution
        self.report = report or {}
        self.segments: dict[str, RoadSegment] = {s.segment_id: s for s in segs}
        if len(self.segments) != len(segs):
            raise RoadDataError("DUPLICATE_SEGMENT_ID")
        self.nodes: dict[str, tuple[float, float]] = {}
        for s in segs:
            c = s.geometry["coordinates"]
            self.nodes.setdefault(s.from_node, (c[0][0], c[0][1]))
            self.nodes.setdefault(s.to_node, (c[-1][0], c[-1][1]))
        self.routable_nodes = sorted({n for s in segs if not s.restrictions for n in (s.from_node, s.to_node)})
        self._ids = [s.segment_id for s in segs]
        self._index = {sid: i for i, sid in enumerate(self._ids)}
        self._at_node: dict[str, list[str]] = {}
        for s in segs:
            self._at_node.setdefault(s.from_node, []).append(s.segment_id)
            if s.to_node != s.from_node:
                self._at_node.setdefault(s.to_node, []).append(s.segment_id)
        self._lines = [LineString(s.geometry["coordinates"]) for s in segs]
        self._tree = STRtree(self._lines) if self._lines else None
        self._node_ids = sorted(self.nodes)
        self._node_tree = STRtree([Point(self.nodes[n]) for n in self._node_ids]) if self._node_ids else None
        self._metric: dict[str, dict[str, Any]] = {}
        dump = [s.model_dump(mode="json") for s in segs]
        self.revision = hashlib.sha256(json.dumps({"network_id": network_id, "classification": self.classification.value,
                                                   "segments": dump}, sort_keys=True).encode()).hexdigest()[:16]
        times = [s.last_updated for s in segs if s.last_updated is not None]
        self.data_as_of = max(times) if times else None
        self.bounds = (tuple(float(v) for v in shapely.total_bounds(self._lines)) if self._lines else None)

    # ------------------------------------------------------------------ queries
    def ids_in_bounds(self, bounds: tuple[float, float, float, float]) -> list[str]:
        if self._tree is None:
            return []
        return sorted(self._ids[i] for i in self._tree.query(shapely.box(*bounds)))

    def lonlat_line(self, segment_id: str) -> LineString:
        return self._lines[self._index[segment_id]]

    def metric_line(self, lm: LocalMetric, segment_id: str):
        cache = self._metric.setdefault(lm.crs, {})
        g = cache.get(segment_id)
        if g is None:
            g = lm.to_metric(LineString(self.segments[segment_id].geometry["coordinates"]))
            shapely.prepare(g)
            cache[segment_id] = g
        return g

    def nearest_node(self, lon: float, lat: float, max_m: float, *, routable_only: bool = True
                     ) -> Optional[tuple[str, float]]:
        """Closest node within ``max_m`` (geodesic), ties broken by node id; None if there is none."""
        if self._node_tree is None:
            return None
        dlat = max_m / 111_000.0 * 1.25 + 1e-6
        dlon = dlat / max(math.cos(math.radians(lat)), 0.05)
        idx = sorted(self._node_tree.query(shapely.box(lon - dlon, lat - dlat, lon + dlon, lat + dlat)))
        allowed = set(self.routable_nodes) if routable_only else None
        cands = [self._node_ids[i] for i in idx if allowed is None or self._node_ids[i] in allowed]
        if not cands:
            return None
        lons = np.array([self.nodes[n][0] for n in cands])
        lats = np.array([self.nodes[n][1] for n in cands])
        _, _, d = GEOD.inv(np.full(len(cands), lon), np.full(len(cands), lat), lons, lats)
        best = min(((float(di), n) for di, n in zip(d, cands) if di <= max_m), default=None)
        return (best[1], best[0]) if best else None

    def segments_at(self, node_id: str) -> list[str]:
        return sorted(self._at_node.get(node_id, []))

    def summary(self) -> dict[str, Any]:
        segs = list(self.segments.values())
        return {"network_id": self.network_id, "classification": self.classification.value, "source": self.source,
                "attribution": self.attribution, "revision": self.revision, "segments": len(segs),
                "nodes": len(self.nodes), "segments_with_speed": sum(1 for s in segs if s.speed_kmh is not None),
                "segments_with_restrictions": sum(1 for s in segs if s.restrictions),
                "segments_with_closure_in_data": sum(1 for s in segs if s.closure_status),
                "data_as_of": self.data_as_of.isoformat() if self.data_as_of else None,
                "bounds": list(self.bounds) if self.bounds else None, "load_report": self.report}


def load_network_geojson(fc: Any, *, network_id: Optional[str] = None, source: Optional[str] = None,
                         split_at_junctions: bool = True) -> RoadNetwork:
    if not isinstance(fc, dict) or fc.get("type") != "FeatureCollection":
        raise RoadDataError("NOT_A_GEOJSON_FEATURE_COLLECTION")
    meta = fc.get("metadata") or {}
    cls_raw = str(meta.get("data_classification", "")).upper()
    if cls_raw not in ("REAL", "SYNTHETIC"):
        raise RoadDataError("METADATA_DATA_CLASSIFICATION_REQUIRED: declare REAL or SYNTHETIC")
    cls = RecordClass(cls_raw)
    network_id = str(network_id or meta.get("network_id") or "")
    if not SEGMENT_ID.match(network_id):
        raise RoadDataError("NETWORK_ID_MISSING_OR_INVALID")
    source = str(source or meta.get("source") or "")
    if not source:
        raise RoadDataError("METADATA_SOURCE_REQUIRED")
    skipped: Counter = Counter()
    errors: list[str] = []
    raw: list[tuple[str, dict, list, bool]] = []
    feats = fc.get("features") or []
    for i, f in enumerate(feats):
        try:
            props = (f or {}).get("properties") or {}
            osm = "highway" in props
            if osm and str(props["highway"]).lower() in NON_MOTOR_HIGHWAY:
                skipped["NON_MOTOR_HIGHWAY"] += 1
                continue
            base = props.get("segment_id") or props.get("@id") or props.get("id") or f.get("id") or props.get("osm_id")
            if base is None or not SEGMENT_ID.match(str(base)):
                raise RoadDataError("SEGMENT_ID_MISSING_OR_INVALID")
            parts = [_clean(c) for c in _parts(f.get("geometry"))]
            for k, coords in enumerate(parts):
                raw.append((str(base) if len(parts) == 1 else f"{base}#{k}", props, coords, osm))
        except RoadDataError as exc:
            skipped[str(exc).split(":")[0]] += 1
            if len(errors) < 50:
                errors.append(f"feature[{i}]: {exc}")
    counts = Counter(node_key(*c) for _, _, coords, _ in raw for c in coords) if split_at_junctions else Counter()
    segments: list[RoadSegment] = []
    seen: set[str] = set()
    split_count = 0
    for rid, props, coords, osm in raw:
        pieces = _split(coords, counts) if split_at_junctions else [coords]
        split_count += len(pieces) - 1
        for k, pc in enumerate(pieces):
            sid = rid if len(pieces) == 1 else f"{rid}:{k}"
            try:
                if sid in seen:
                    raise RoadDataError("DUPLICATE_SEGMENT_ID")
                seg = _segment(sid, rid, props, pc, osm, cls, source)
            except (RoadDataError, ValueError) as exc:
                skipped[str(exc).split(":")[0][:60]] += 1
                if len(errors) < 50:
                    errors.append(f"{sid}: {exc}")
                continue
            seen.add(sid)
            segments.append(seg)
    if not segments:
        raise RoadDataError("NO_USABLE_SEGMENT")
    report = {"features": len(feats), "segments_loaded": len(segments), "junction_splits": split_count,
              "skipped": dict(sorted(skipped.items())), "errors": errors}
    return RoadNetwork(network_id=network_id, classification=cls, source=source, segments=segments, report=report,
                       attribution=meta.get("attribution"))


def load_network_file(path: Path | str) -> RoadNetwork:
    p = Path(path)
    with p.open("r", encoding="utf-8") as fh:
        fc = json.load(fh)
    meta = fc.get("metadata") or {} if isinstance(fc, dict) else {}
    return load_network_geojson(fc, network_id=meta.get("network_id") or p.stem.replace(" ", "_"),
                                source=meta.get("source") or f"file:{p.name}")


class RoadNetworkRegistry:
    """Networks by id. A SYNTHETIC incident only ever uses SYNTHETIC networks and a real one REAL networks."""

    def __init__(self):
        self._nets: dict[str, RoadNetwork] = {}

    def add(self, net: RoadNetwork) -> None:
        self._nets[net.network_id] = net

    def get(self, network_id: str) -> Optional[RoadNetwork]:
        return self._nets.get(network_id)

    def for_area(self, classification: RecordClass, bounds: tuple[float, float, float, float]) -> list[RoadNetwork]:
        box = shapely.box(*bounds)
        return [n for _, n in sorted(self._nets.items())
                if n.classification == classification and n.bounds and shapely.box(*n.bounds).intersects(box)]

    def summaries(self) -> list[dict[str, Any]]:
        return [n.summary() for _, n in sorted(self._nets.items())]
