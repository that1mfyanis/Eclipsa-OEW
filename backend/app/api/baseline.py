"""M0 baseline B as a read-only API (audit section 4A).

Where the data comes from, when M0 produced it, what M0 accepted, removed or quarantined, and the
FIRMS detections and EONET events themselves. Values are served as M0 stored them: an unknown FRP,
confidence, satellite or day/night flag stays null, and nothing is recomputed or filled in.
``as_of`` is M0's logical build clock (the last accepted dataset timestamp), not wall-clock time.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Query

from app.modules.baseline.loader import Baseline

from .errors import ApiError
from .state import get_state

router = APIRouter(prefix="/api/v1/baseline", tags=["M0 baseline (read-only)"])

QUARANTINE_COLLECTIONS = ("depots", "detections", "event_geometries", "events", "weather", "zones")
# The list view leaves out ``raw`` (the source row as text); GET /detections/{id} returns it.
DETECTION_LIST_FIELDS = ("id", "lat", "lon", "acquired_at", "frp_mw", "confidence_raw", "confidence_level",
                         "satellite", "sensor", "daynight", "scan_m", "track_m", "synthetic", "scenario_id",
                         "revision", "source", "provenance", "quality_flags")


def _baseline() -> Baseline:
    return get_state().baseline


def _meta(b: Baseline, artifact: str, source: Optional[str] = None) -> dict:
    m = b.manifest
    out = {"artifact": artifact, "artifact_sha256": (m.get("output_sha256") or {}).get(artifact),
           "as_of": m.get("as_of"), "generated_at": m.get("generated_at"), "revision_id": b.revision_id,
           "manifest_sha256": b.manifest_sha256, "schema_version": m.get("schema_version")}
    if source is not None:
        out["source"] = (m.get("sources") or {}).get(source)
    return out


def _parse_bbox(bbox: Optional[str]) -> Optional[tuple[float, float, float, float]]:
    if bbox is None:
        return None
    try:
        w, s, e, n = (float(x) for x in bbox.split(","))
    except ValueError:
        raise ApiError(422, "INVALID_BBOX", "bbox must be four numbers: W,S,E,N in degrees", {"bbox": bbox})
    if not (-180.0 <= w <= e <= 180.0 and -90.0 <= s <= n <= 90.0):
        raise ApiError(422, "INVALID_BBOX", "bbox must satisfy -180 <= W <= E <= 180 and -90 <= S <= N <= 90",
                       {"bbox": bbox})
    return w, s, e, n


def _utc(t: Optional[datetime]) -> Optional[datetime]:
    if t is None:
        return None
    return t.replace(tzinfo=timezone.utc) if t.tzinfo is None else t.astimezone(timezone.utc)


def _time_window(start: Optional[datetime], end: Optional[datetime]) -> tuple[Optional[datetime], Optional[datetime]]:
    t0, t1 = _utc(start), _utc(end)
    if t0 is not None and t1 is not None and t0 > t1:
        raise ApiError(422, "INVALID_TIME_RANGE", "start is after end",
                       {"start": t0.isoformat(), "end": t1.isoformat()})
    return t0, t1


def _in_box(lon: float, lat: float, box: Optional[tuple[float, float, float, float]]) -> bool:
    return box is None or (box[0] <= lon <= box[2] and box[1] <= lat <= box[3])


def _positions(geometry: dict) -> list:
    """Every [lon, lat] position of a Point, LineString, Polygon or Multi* geometry."""
    stack, out = [geometry.get("coordinates")], []
    while stack:
        c = stack.pop()
        if isinstance(c, (list, tuple)) and c and isinstance(c[0], (int, float)):
            out.append(c)
        elif isinstance(c, (list, tuple)):
            stack.extend(c)
    return out


def _geometry_meets_box(geometry: dict, box: tuple[float, float, float, float]) -> bool:
    """True when the geometry's bounding box intersects ``box`` (a point must lie inside it)."""
    pts = _positions(geometry)
    if not pts:
        return False
    lons, lats = [p[0] for p in pts], [p[1] for p in pts]
    return min(lons) <= box[2] and max(lons) >= box[0] and min(lats) <= box[3] and max(lats) >= box[1]


@router.get("")
def baseline_status():
    """Source, update time and processing status of the loaded M0 snapshot.

    ``status`` is LOADED when every artifact the manifest lists is present with the listed SHA-256,
    otherwise INTEGRITY_FAILED (the data endpoints keep serving; the check is reported, not hidden).
    The manifest itself is always verified: the loader refuses any manifest other than snapshot B's."""
    b = _baseline()
    m, q = b.manifest, b.quality_report
    integrity = b.artifact_check
    ok = not (integrity["missing"] or integrity["mismatched"])
    return {
        "status": "LOADED" if ok else "INTEGRITY_FAILED",
        "manifest_verified": True,
        "artifacts": integrity,
        "schema_version": m.get("schema_version"), "mode": m.get("mode"),
        "scenario_id": m.get("scenario_id"), "revision": m.get("revision"), "revision_id": b.revision_id,
        "manifest_sha256": b.manifest_sha256,
        "as_of": m.get("as_of"), "generated_at": m.get("generated_at"),
        "time_range": m.get("time_range"), "time_ranges": q.get("time_ranges"),
        "aoi_bbox": (m.get("config") or {}).get("aoi_bbox"),
        "sources": m.get("sources"), "counts": m.get("counts"),
        "quarantine": b.quarantine_counts,
        "accepted_quality_flags": q.get("accepted_quality_flags"),
        "accepted_null_counts": q.get("accepted_null_counts"),
        "assumptions": m.get("assumptions"),
    }


@router.get("/quality")
def baseline_quality():
    """The M0 quality report as stored: counts, null counts, flags, duplicate reasons, raw field issues."""
    b = _baseline()
    return {"report": b.quality_report, **_meta(b, "quality_report.json")}


@router.get("/quarantine/{collection}")
def baseline_quarantine(collection: str, kind: Literal["duplicates", "rejected"] = "rejected",
                        limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0)):
    """Records M0 set aside: exact or key duplicates (with the first row kept), or rejected rows (with reasons)."""
    if collection not in QUARANTINE_COLLECTIONS:
        raise ApiError(404, "UNKNOWN_COLLECTION", f"unknown collection {collection}",
                       {"collection": collection, "known": list(QUARANTINE_COLLECTIONS)})
    b = _baseline()
    rows = b.quarantine_records(collection, kind)
    return {"collection": collection, "kind": kind, "total": len(rows), "offset": offset, "limit": limit,
            "items": rows[offset:offset + limit], **_meta(b, f"quarantine/{collection}_{kind}.jsonl")}


@router.get("/detections")
def baseline_detections(
        bbox: Optional[str] = Query(None, description="W,S,E,N in degrees (EPSG:4326)"),
        start: Optional[datetime] = Query(None, description="acquired_at >= start; UTC when no offset is given"),
        end: Optional[datetime] = Query(None, description="acquired_at <= end; UTC when no offset is given"),
        limit: int = Query(200, ge=1, le=1000), offset: int = Query(0, ge=0)):
    """FIRMS detections, newest first (ties by id). ``total`` counts every match; page with ``offset``.

    ``time_range`` is the first and last ``acquired_at`` of all matches, not only of this page."""
    b = _baseline()
    box = _parse_bbox(bbox)
    t0, t1 = _time_window(start, end)
    sel = [r for r in b.detections
           if _in_box(r["lon"], r["lat"], box)
           and (t0 is None or r["acquired_at"] >= t0) and (t1 is None or r["acquired_at"] <= t1)]
    return {"total": len(sel), "offset": offset, "limit": limit,
            "items": [{k: r[k] for k in DETECTION_LIST_FIELDS} for r in sel[offset:offset + limit]],
            "time_range": {"start": sel[-1]["acquired_at"], "end": sel[0]["acquired_at"]} if sel else None,
            "filters": {"bbox": list(box) if box else None, "start": t0, "end": t1},
            **_meta(b, "detections.parquet", source="detections")}


@router.get("/detections/{detection_id}")
def baseline_detection(detection_id: str):
    """One detection with every stored field, including ``raw`` (the source row as text)."""
    b = _baseline()
    r = b.detections_by_id.get(detection_id)
    if r is None:
        raise ApiError(404, "DETECTION_NOT_FOUND", f"unknown detection {detection_id}", {"id": detection_id})
    return {"detection": r, **_meta(b, "detections.parquet", source="detections")}


@router.get("/events")
def baseline_events(
        bbox: Optional[str] = Query(None, description="W,S,E,N in degrees; matches when a geometry's "
                                                     "bounding box intersects it"),
        category: Optional[str] = Query(None, description="EONET category id, e.g. wildfires"),
        start: Optional[datetime] = Query(None, description="a geometry valid_at >= start"),
        end: Optional[datetime] = Query(None, description="a geometry valid_at <= end"),
        limit: int = Query(200, ge=1, le=1000), offset: int = Query(0, ge=0)):
    """EONET events with their geometries, newest first. Absent closure or sources stay null."""
    b = _baseline()
    box = _parse_bbox(bbox)
    t0, t1 = _time_window(start, end)

    def keep(e: dict) -> bool:
        if category is not None and not any((c or {}).get("id") == category for c in e.get("categories") or []):
            return False
        geoms = e["geometries"]
        if box is not None:
            geoms = [g for g in geoms if _geometry_meets_box(g["geometry"], box)]
        if t0 is not None or t1 is not None:
            geoms = [g for g in geoms if g["valid_at"] is not None
                     and (t0 is None or g["valid_at"] >= t0) and (t1 is None or g["valid_at"] <= t1)]
        return bool(geoms) if (box is not None or t0 is not None or t1 is not None) else True

    sel = [e for e in b.events if keep(e)]
    return {"total": len(sel), "offset": offset, "limit": limit, "items": sel[offset:offset + limit],
            "filters": {"bbox": list(box) if box else None, "category": category, "start": t0, "end": t1},
            **_meta(b, "events.parquet", source="events")}
