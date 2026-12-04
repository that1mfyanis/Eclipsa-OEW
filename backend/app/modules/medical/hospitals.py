"""Hospital and medical-facility registry for M22.

A record says where a facility is and what a source states about it. Being listed never means that a
facility is operating, has an emergency department or accepts patients: each of those attributes carries
its own status (VERIFIED / NOT_VERIFIED / NOT_PROVIDED / UNKNOWN) and stays NOT_PROVIDED when the source is
silent. A plain value in a dataset is a claim of that dataset (NOT_VERIFIED); VERIFIED needs an explicit
verification (status, source and time) in the record.

Provider: a GeoJSON FeatureCollection with OEW properties or OpenStreetMap / Healthsites tags (``amenity``,
``healthcare``, ``emergency``, ``addr:*``, ``healthcare:speciality``). ``metadata.data_classification``
(REAL or SYNTHETIC) is required. REAL and SYNTHETIC records live in separate registries and are never mixed.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import threading
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from shapely.geometry import shape

from app.core.geo import GEOD

from .contracts import Attr, AttrStatus, HospitalRecord, RecordClass

FACILITY_AMENITIES = {"hospital", "clinic", "doctors"}
FACILITY_HEALTHCARE = {"hospital", "clinic", "centre", "doctor", "emergency_ward"}
OPERATIONAL_VALUES = {"OPERATIONAL", "LIMITED", "CLOSED"}
CAPACITY_VALUES = {"AVAILABLE", "LIMITED", "FULL"}
DUPLICATE_SAME_NAME_M = 200.0     # flag (never merge) same-name records closer than this
DUPLICATE_ANY_NAME_M = 30.0       # flag (never merge) any two records closer than this
_ID = re.compile(r"^[A-Za-z0-9_.:/\-]{1,96}$")


class HospitalDataError(ValueError):
    pass


def _dt(v: Any) -> Optional[datetime]:
    if v is None:
        return None
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else None


def _norm_name(name: Optional[str]) -> str:
    if not name:
        return ""
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _attr(raw: Any, *, source: str, as_of: Optional[datetime], allowed: Optional[set] = None,
          kind: str = "value") -> Attr:
    """A dataset value. A dict may carry an explicit verification ({value, status, source, as_of})."""
    if raw is None:
        return Attr()
    if isinstance(raw, dict) and ("value" in raw or "status" in raw):
        value = raw.get("value")
        status = AttrStatus(str(raw.get("status", "NOT_VERIFIED")).upper())
        src, when = raw.get("source") or source, _dt(raw.get("as_of")) or as_of
        if status == AttrStatus.VERIFIED and (raw.get("source") is None or _dt(raw.get("as_of")) is None):
            raise HospitalDataError(f"{kind.upper()}_VERIFIED_WITHOUT_SOURCE_AND_TIME")
    else:
        value, status, src, when = raw, AttrStatus.NOT_VERIFIED, source, as_of
    if value is None and status in (AttrStatus.VERIFIED, AttrStatus.NOT_VERIFIED):
        status = AttrStatus.UNKNOWN
    if allowed is not None and value is not None:
        value = str(value).upper()
        if value not in allowed:
            raise HospitalDataError(f"{kind.upper()}_VALUE_INVALID:{value}")
    return Attr(value=value, status=status, source=src, as_of=when)


def internal_id(source: str, source_record_id: str) -> str:
    return "H-" + hashlib.sha256(f"{source}|{source_record_id}".encode()).hexdigest()[:12]


def _location(geometry: Any) -> tuple[float, float, dict]:
    if not isinstance(geometry, dict) or geometry.get("type") not in ("Point", "Polygon", "MultiPolygon"):
        raise HospitalDataError(f"GEOMETRY_TYPE_UNSUPPORTED:{(geometry or {}).get('type')}")
    try:
        g = shape(geometry)
    except Exception as exc:
        raise HospitalDataError(f"GEOMETRY_UNREADABLE:{type(exc).__name__}")
    if g.is_empty or not g.is_valid:
        raise HospitalDataError("GEOMETRY_INVALID")
    minx, miny, maxx, maxy = g.bounds
    if not all(math.isfinite(v) for v in g.bounds) or minx < -180 or maxx > 180 or miny < -90 or maxy > 90:
        raise HospitalDataError("COORDINATES_OUT_OF_RANGE")
    p = g if g.geom_type == "Point" else g.representative_point()
    return float(p.x), float(p.y), geometry


def _entrance(raw: Any, *, source: str, as_of: Optional[datetime]) -> Attr:
    if raw is None:
        return Attr()
    a = _attr(raw, source=source, as_of=as_of, kind="emergency_entrance")
    v = a.value
    if v is not None:
        try:
            lon, lat = float(v["lon"]), float(v["lat"])
        except (TypeError, KeyError, ValueError):
            raise HospitalDataError("EMERGENCY_ENTRANCE_MALFORMED")
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise HospitalDataError("EMERGENCY_ENTRANCE_OUT_OF_RANGE")
        a = a.model_copy(update={"value": {"lon": lon, "lat": lat}})
    return a


def _record(f: dict, *, cls: RecordClass, source: str, as_of: Optional[datetime]) -> Optional[HospitalRecord]:
    props = f.get("properties") or {}
    lon, lat, geom = _location(f.get("geometry"))
    osm = "amenity" in props or "healthcare" in props
    if osm:
        amenity, healthcare = str(props.get("amenity", "")).lower(), str(props.get("healthcare", "")).lower()
        if amenity not in FACILITY_AMENITIES and healthcare not in FACILITY_HEALTHCARE:
            return None
        rid = props.get("@id") or props.get("id") or f.get("id") or props.get("osm_id")
        when = _dt(props.get("@timestamp") or props.get("timestamp")) or as_of
        addr = ", ".join(str(props[k]) for k in ("addr:housenumber", "addr:street", "addr:city", "addr:postcode")
                         if props.get(k))
        emergency = props.get("emergency")
        ed = Attr() if emergency is None else Attr(
            value=str(emergency).lower() == "yes", status=AttrStatus.NOT_VERIFIED, source=source, as_of=when)
        specs = props.get("healthcare:speciality")
        op = props.get("operational_status") or props.get("operational")
        return HospitalRecord(
            hospital_id=internal_id(source, str(rid)) if rid else "", source=source,
            source_record_id=str(rid or ""), record_classification=cls, name=props.get("name"), lon=lon, lat=lat,
            geometry=geom, address=Attr(value=addr, status=AttrStatus.NOT_VERIFIED, source=source, as_of=when)
            if addr else Attr(), facility_type=Attr(value=healthcare or amenity, status=AttrStatus.NOT_VERIFIED,
                                                    source=source, as_of=when),
            emergency_department=ed,
            specialities=Attr(value=[s.strip() for s in str(specs).split(";") if s.strip()],
                              status=AttrStatus.NOT_VERIFIED, source=source, as_of=when) if specs else Attr(),
            operational_status=(Attr(value="OPERATIONAL" if str(op).lower() in ("operational", "yes") else "CLOSED"
                                     if str(op).lower() in ("closed", "non_operational", "no") else None,
                                     status=AttrStatus.NOT_VERIFIED, source=source, as_of=when)
                                if op is not None else Attr()),
            attribution=props.get("attribution"), last_verified_at=None)
    rid = props.get("source_record_id") or props.get("hospital_id") or f.get("id")
    when = _dt(props.get("last_updated")) or as_of
    return HospitalRecord(
        hospital_id=str(props.get("hospital_id") or (internal_id(source, str(rid)) if rid else "")),
        source=source, source_record_id=str(rid or ""), record_classification=cls, name=props.get("name"),
        lon=lon, lat=lat, geometry=geom,
        address=_attr(props.get("address"), source=source, as_of=when, kind="address"),
        facility_type=_attr(props.get("facility_type"), source=source, as_of=when, kind="facility_type"),
        emergency_department=_attr(props.get("emergency_department"), source=source, as_of=when,
                                   kind="emergency_department"),
        emergency_capabilities=_attr(props.get("emergency_capabilities"), source=source, as_of=when,
                                     kind="emergency_capabilities"),
        specialities=_attr(props.get("specialities"), source=source, as_of=when, kind="specialities"),
        operational_status=_attr(props.get("operational_status"), source=source, as_of=when,
                                 allowed=OPERATIONAL_VALUES, kind="operational_status"),
        capacity_status=_attr(props.get("capacity_status"), source=source, as_of=when, allowed=CAPACITY_VALUES,
                              kind="capacity_status"),
        emergency_entrance=_entrance(props.get("emergency_entrance"), source=source, as_of=when),
        ambulance_station=_attr(props.get("ambulance_station"), source=source, as_of=when, kind="ambulance_station"),
        attribution=props.get("attribution"), last_verified_at=_dt(props.get("last_verified_at")))


def parse_hospital_geojson(fc: Any, *, source: Optional[str] = None) -> tuple[RecordClass, list[HospitalRecord], dict]:
    if not isinstance(fc, dict) or fc.get("type") != "FeatureCollection":
        raise HospitalDataError("NOT_A_GEOJSON_FEATURE_COLLECTION")
    meta = fc.get("metadata") or {}
    cls_raw = str(meta.get("data_classification", "")).upper()
    if cls_raw not in ("REAL", "SYNTHETIC"):
        raise HospitalDataError("METADATA_DATA_CLASSIFICATION_REQUIRED: declare REAL or SYNTHETIC")
    cls = RecordClass(cls_raw)
    source = str(source or meta.get("source") or "")
    if not source:
        raise HospitalDataError("METADATA_SOURCE_REQUIRED")
    as_of = _dt(meta.get("as_of"))
    records, errors, skipped = [], [], 0
    feats = fc.get("features") or []
    for i, f in enumerate(feats):
        try:
            rec = _record(f or {}, cls=cls, source=source, as_of=as_of)
            if rec is None:
                skipped += 1
                continue
            if not rec.source_record_id or not _ID.match(rec.source_record_id) or not _ID.match(rec.hospital_id):
                raise HospitalDataError("RECORD_ID_MISSING_OR_INVALID")
            records.append(rec)
        except (HospitalDataError, ValueError) as exc:
            if len(errors) < 50:
                errors.append(f"feature[{i}]: {str(exc)[:200]}")
    return cls, records, {"features": len(feats), "parsed": len(records), "not_a_facility": skipped,
                          "rejected": len(feats) - len(records) - skipped, "errors": errors}


class HospitalRegistry:
    """Records of one classification. Re-ingesting a source record replaces it (idempotent)."""

    def __init__(self, classification: RecordClass):
        self.classification = RecordClass(classification)
        self._records: dict[str, HospitalRecord] = {}
        self._datasets: dict[str, dict] = {}
        self._lock = threading.RLock()

    def ingest(self, records: list[HospitalRecord], *, dataset_id: str, report: Optional[dict] = None) -> dict:
        added = updated = unchanged = 0
        with self._lock:
            for r in records:
                if r.record_classification != self.classification:
                    raise HospitalDataError("RECORD_CLASSIFICATION_DOES_NOT_MATCH_REGISTRY")
                old = self._records.get(r.hospital_id)
                if old is not None and (old.source, old.source_record_id) != (r.source, r.source_record_id):
                    raise HospitalDataError(f"HOSPITAL_ID_COLLISION:{r.hospital_id}")
                if old is None:
                    added += 1
                elif old.model_dump(exclude={"quality_flags"}) == r.model_dump(exclude={"quality_flags"}):
                    unchanged += 1
                else:
                    updated += 1
                self._records[r.hospital_id] = r
            self._flag_duplicates()
            summary = {"dataset_id": dataset_id, "added": added, "updated": updated, "unchanged": unchanged,
                       **({"parse_report": report} if report else {})}
            self._datasets[dataset_id] = summary
        return summary

    def _flag_duplicates(self) -> None:
        recs = sorted(self._records.values(), key=lambda r: r.hospital_id)
        flags: dict[str, set[str]] = {r.hospital_id: set() for r in recs}
        for i, a in enumerate(recs):
            for b in recs[i + 1:]:
                if abs(a.lat - b.lat) > 0.01 or abs(a.lon - b.lon) > 0.02:
                    continue
                _, _, d = GEOD.inv(a.lon, a.lat, b.lon, b.lat)
                same = _norm_name(a.name) and _norm_name(a.name) == _norm_name(b.name)
                if d <= DUPLICATE_ANY_NAME_M or (same and d <= DUPLICATE_SAME_NAME_M):
                    flags[a.hospital_id].add(f"POSSIBLE_DUPLICATE_OF:{b.hospital_id}")
                    flags[b.hospital_id].add(f"POSSIBLE_DUPLICATE_OF:{a.hospital_id}")
        for r in recs:
            base = [q for q in r.quality_flags if not q.startswith("POSSIBLE_DUPLICATE_OF:")]
            self._records[r.hospital_id] = r.model_copy(update={"quality_flags": base + sorted(flags[r.hospital_id])})

    def records(self) -> list[HospitalRecord]:
        with self._lock:
            return [self._records[k] for k in sorted(self._records)]

    def get(self, hospital_id: str) -> Optional[HospitalRecord]:
        with self._lock:
            return self._records.get(hospital_id)

    @property
    def revision(self) -> str:
        with self._lock:
            dump = [self._records[k].model_dump(mode="json") for k in sorted(self._records)]
        return hashlib.sha256(json.dumps(dump, sort_keys=True).encode()).hexdigest()[:16]

    def quality_report(self) -> dict[str, Any]:
        recs = self.records()

        def count(attr: str, status: AttrStatus) -> int:
            return sum(1 for r in recs if getattr(r, attr).status == status)

        attrs = ("emergency_department", "operational_status", "capacity_status", "emergency_entrance",
                 "ambulance_station", "specialities", "address")
        return {"classification": self.classification.value, "records": len(recs), "revision": self.revision,
                "datasets": [self._datasets[k] for k in sorted(self._datasets)],
                "attribute_status": {a: {s.value: count(a, s) for s in AttrStatus} for a in attrs},
                "possible_duplicates": sum(1 for r in recs if any(q.startswith("POSSIBLE_DUPLICATE_OF:")
                                                                  for q in r.quality_flags)),
                "note": "Listing a facility never means it is operating or accepting patients."}


class HospitalDatasets:
    def __init__(self):
        self.real = HospitalRegistry(RecordClass.REAL)
        self.synthetic = HospitalRegistry(RecordClass.SYNTHETIC)

    def registry(self, cls: RecordClass) -> HospitalRegistry:
        return self.real if RecordClass(cls) == RecordClass.REAL else self.synthetic

    def ingest_geojson(self, fc: Any, *, dataset_id: str, source: Optional[str] = None) -> dict:
        cls, records, report = parse_hospital_geojson(fc, source=source)
        return self.registry(cls).ingest(records, dataset_id=dataset_id, report=report)

    def ingest_file(self, path: Path | str) -> dict:
        p = Path(path)
        with p.open("r", encoding="utf-8") as fh:
            fc = json.load(fh)
        meta = fc.get("metadata") or {} if isinstance(fc, dict) else {}
        return self.ingest_geojson(fc, dataset_id=str(meta.get("dataset_id") or p.stem),
                                   source=meta.get("source") or f"file:{p.name}")
