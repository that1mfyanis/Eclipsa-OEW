from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from shapely.geometry import Point

from ...spatial import geometry_from_geojson
from ..contracts import clamp, iso, median, parse_datetime, utc_now
from ..data import Detection
from ..geo import (
    area_km2,
    buffer_wgs84,
    cluster_points,
    convex_hull_or_buffer,
    direction_between,
    geometry_centroid,
    grid_key,
    intersection_over_union,
    metric_distance_m,
)
from .contracts import DetectionInput, TemporalRefreshRequest


RELATIONSHIP_CONTINUATION = "CONTINUATION"
RELATIONSHIP_NEW = "NEW_INCIDENT"
RELATIONSHIP_SPLIT = "SPLIT"
RELATIONSHIP_MERGED = "MERGED"
RELATIONSHIP_REACTIVATION = "POSSIBLE_REACTIVATION"


@dataclass(slots=True)
class ClusterSnapshot:
    window_start: datetime
    observed_at: datetime
    geometry: Any
    centroid_lon: float
    centroid_lat: float
    detection_ids: list[str]
    detection_count: int
    unique_cells: list[str]
    frp_values: list[float]
    frp_mean: float | None
    frp_median: float | None
    frp_max: float | None
    frp_total: float | None
    track_id: str | None = None
    relationship: str | None = None
    association_score: float | None = None
    parent_track_ids: list[str] = field(default_factory=list)
    quality_flags: list[str] = field(default_factory=list)

    @property
    def id(self) -> str:
        seed = f"{self.track_id or 'UNASSIGNED'}|{self.window_start.isoformat()}"
        return "TSNAP-" + hashlib.sha1(seed.encode("utf-8")).hexdigest()[:12].upper()

    def to_payload(self) -> dict[str, Any]:
        from shapely.geometry import mapping

        return {
            "snapshot_id": self.id,
            "track_id": self.track_id,
            "observed_at": iso(self.observed_at),
            "window_start": iso(self.window_start),
            "geometry": mapping(self.geometry),
            "centroid": {"lon": self.centroid_lon, "lat": self.centroid_lat},
            "detection_ids": self.detection_ids,
            "detection_count": self.detection_count,
            "unique_cells": self.unique_cells,
            "frp": {
                "mean": self.frp_mean,
                "median": self.frp_median,
                "max": self.frp_max,
                "total": self.frp_total,
                "sample_count": len(self.frp_values),
            },
            "extent_area_km2": area_km2(self.geometry),
            "relationship": self.relationship,
            "association_score": self.association_score,
            "parent_track_ids": self.parent_track_ids,
            "quality_flags": self.quality_flags,
        }


def stable_track_id(incident_id: str, seed: str) -> str:
    digest = hashlib.sha1(f"{incident_id}|{seed}".encode("utf-8")).hexdigest()[:10].upper()
    return f"TRACK-{digest}"


def _explicit_detections(values: list[DetectionInput]) -> list[Detection]:
    result: list[Detection] = []
    for item in values:
        result.append(
            Detection(
                detection_id=item.detection_id or item.id or f"DET-{len(result)}",
                lon=item.lon_value(),
                lat=item.lat_value(),
                acquired_at=item.acquired_at,
                frp_mw=item.frp_mw if item.frp_mw is not None and item.frp_mw >= 0 else None,
                confidence=item.confidence,
                satellite=item.satellite,
                sensor=item.sensor,
                daynight=item.daynight,
                quality_flags=[],
            )
        )
    return result


def _window_start(value: datetime, minutes: int) -> datetime:
    seconds = minutes * 60
    stamp = math.floor(value.timestamp() / seconds) * seconds
    return datetime.fromtimestamp(stamp, tz=UTC)


def _hungarian(cost: list[list[float]]) -> list[int]:
    """Hungarian assignment for a minimisation cost matrix (n <= m)."""
    if not cost:
        return []
    n = len(cost)
    m = len(cost[0])
    if n > m:
        raise ValueError("Hungarian implementation expects n <= m")
    infinity = float("inf")
    u = [0.0] * (n + 1)
    v = [0.0] * (m + 1)
    p = [0] * (m + 1)
    way = [0] * (m + 1)
    for row in range(1, n + 1):
        p[0] = row
        column0 = 0
        minv = [infinity] * (m + 1)
        used = [False] * (m + 1)
        while True:
            used[column0] = True
            row0 = p[column0]
            delta = infinity
            column1 = 0
            for column in range(1, m + 1):
                if used[column]:
                    continue
                current = cost[row0 - 1][column - 1] - u[row0] - v[column]
                if current < minv[column]:
                    minv[column] = current
                    way[column] = column0
                if minv[column] < delta:
                    delta = minv[column]
                    column1 = column
            for column in range(m + 1):
                if used[column]:
                    u[p[column]] += delta
                    v[column] -= delta
                else:
                    minv[column] -= delta
            column0 = column1
            if p[column0] == 0:
                break
        while True:
            column1 = way[column0]
            p[column0] = p[column1]
            column0 = column1
            if column0 == 0:
                break
    assignment = [-1] * n
    for column in range(1, m + 1):
        if p[column]:
            assignment[p[column] - 1] = column - 1
    return assignment


def _assignment(previous: list[ClusterSnapshot], current: list[ClusterSnapshot], threshold: float) -> dict[int, tuple[int, float]]:
    """Return current index -> (previous index, score) for accepted matches."""
    if not previous or not current:
        return {}
    size = max(len(previous), len(current))
    cost: list[list[float]] = []
    scores: list[list[float]] = []
    for prev in previous:
        row_scores = []
        for curr in current:
            score = _association_score(prev, curr)
            row_scores.append(score)
        scores.append(row_scores)
        cost.append([1.0 - score for score in row_scores])
    # Pad to a square minimisation problem with a neutral "no match" cost.
    for row_index in range(size):
        row = cost[row_index] if row_index < len(cost) else []
        row.extend([0.8] * (size - len(row)))
        while len(row) < size:
            row.append(0.8)
        cost[row_index] = row
    while len(cost) < size:
        cost.append([0.8] * size)
    assignment = _hungarian(cost)
    result: dict[int, tuple[int, float]] = {}
    for prev_index, curr_index in enumerate(assignment):
        if curr_index < 0 or prev_index >= len(previous) or curr_index >= len(current):
            continue
        score = scores[prev_index][curr_index]
        if score >= threshold:
            result[curr_index] = (prev_index, score)
    return result


def _association_score(previous: ClusterSnapshot, current: ClusterSnapshot) -> float:
    anchor = (previous.centroid_lon, previous.centroid_lat)
    iou = intersection_over_union(previous.geometry, current.geometry, anchor=anchor)
    distance = metric_distance_m(
        previous.centroid_lon,
        previous.centroid_lat,
        current.centroid_lon,
        current.centroid_lat,
    )
    scale = max(3000.0, math.sqrt(max(area_km2(previous.geometry), 0.01)) * 1200.0)
    proximity = math.exp(-distance / scale)
    gap_hours = abs((current.window_start - previous.window_start).total_seconds()) / 3600.0
    temporal = math.exp(-gap_hours / 8.0)
    signature = 0.0
    if previous.frp_mean is not None and current.frp_mean is not None:
        high = max(previous.frp_mean, current.frp_mean)
        signature = 1.0 if high <= 0 else 1.0 - abs(previous.frp_mean - current.frp_mean) / high
    components = {
        "polygon_iou": iou,
        "centroid_proximity": proximity,
        "temporal_proximity": temporal,
        "thermal_signature_similarity": clamp(signature) if signature else None,
        "wind_compatibility": None,
    }
    weights = {
        "polygon_iou": 0.50,
        "centroid_proximity": 0.25,
        "temporal_proximity": 0.15,
        "thermal_signature_similarity": 0.05,
        "wind_compatibility": 0.05,
    }
    available = {name: value for name, value in components.items() if value is not None}
    total = sum(weights[name] for name in available)
    if total <= 0:
        return 0.0
    return sum(value * weights[name] for name, value in available.items()) / total


def _frp(values: list[float]) -> tuple[float | None, float | None, float | None, float | None]:
    if not values:
        return None, None, None, None
    finite = [value for value in values if math.isfinite(value)]
    if not finite:
        return None, None, None, None
    return sum(finite) / len(finite), median(finite), max(finite), sum(finite)


class TemporalTracker:
    def __init__(self, service: Any):
        self.service = service
        self.database = service.database
        self.store = service.artifacts
        self.datasets = service.datasets

    def refresh(self, request: TemporalRefreshRequest) -> dict[str, Any]:
        if request.incident_id:
            incident_ids = [request.incident_id]
        else:
            rows = self.database.all(
                "SELECT id FROM incidents WHERE provenance != 'SYNTHETIC' OR source NOT LIKE 'fire-risk-preventive%' ORDER BY created_at"
            )
            incident_ids = [row["id"] for row in rows]
        results = [self.refresh_incident(incident_id, request) for incident_id in incident_ids]
        return {
            "generated_at": iso(utc_now()),
            "refreshed": len(results),
            "incidents": results,
            "assumptions": [
                "Acquisition windows group satellite passes; absence of a detection is not extinction.",
                "Thermal footprints are unions of buffered detections, not verified burned areas.",
            ],
        }

    def refresh_incident(self, incident_id: str, request: TemporalRefreshRequest) -> dict[str, Any]:
        from .features import build_temporal_features
        from .evolution import classify_evolution

        row = self.database.one("SELECT * FROM incidents WHERE id=?", (incident_id,))
        if not row:
            raise KeyError(f"Incident not found: {incident_id}")
        incident_geometry = geometry_from_geojson(json.loads(row["observed_geometry_json"]))
        center_lon, center_lat = geometry_centroid(incident_geometry)
        as_of = request.as_of or utc_now()
        detections, quality_flags = self._load_detections(request, incident_geometry, center_lon, center_lat, as_of)
        snapshots = self._build_snapshots(incident_id, detections, request)
        self._persist(incident_id, snapshots)
        tracks = self._track_summaries(snapshots)
        features = build_temporal_features(
            incident_id=incident_id,
            detections=detections,
            snapshots=snapshots,
            as_of=as_of,
            zones=self.service.zones.list(),
            reactivation_gap_hours=request.reactivation_gap_hours,
        )
        evolution = classify_evolution(features, request=request, snapshots=snapshots)
        history = [snapshot.to_payload() for snapshot in snapshots]
        quality_flags = list(
            dict.fromkeys(
                quality_flags + [flag for snap in snapshots for flag in snap.quality_flags]
            )
        )
        payload = {
            **features,
            **evolution,
            "module": "temporal_intelligence",
            "incident_id": incident_id,
            "snapshot_id": snapshots[-1].id if snapshots else None,
            "authoritative_run_id": None,
            "scenario_id": row["provenance"] if "provenance" in row.keys() else None,
            "scenario_scope": "OPERATIONAL_INCIDENT",
            "generated_at": iso(utc_now()),
            "observation_time": iso(snapshots[-1].observed_at) if snapshots else row["observed_at"],
            "model_version": "temporal-intelligence-1.0",
            "data_sources": [
                str(self.datasets.detections_path),
                "incidents table",
                "protected_zones table",
            ],
            "quality_flags": quality_flags,
            "assumptions": [
                "Time since first satellite detection is an observed lower bound, not ignition time.",
                "No observation coverage is not interpreted as extinction.",
                "Track association uses polygon IoU, centroid proximity, temporal continuity and thermal-signature similarity.",
                "Wind compatibility is only available when a wind sample is supplied; this MVP does not fabricate it.",
            ],
            "uncertainty": {
                "kind": "deterministic-relative",
                "calibrated_probability": False,
                "observations_used": len(detections),
                "track_count": len(tracks),
                "statement": "Rule-based evolution state; not a calibrated fire-behaviour probability.",
            },
            "provenance": {
                "engine": "earthwatch-temporal-intelligence",
                "window_minutes": request.window_minutes,
                "association_threshold": request.association_threshold,
                "cluster_radius_m": request.cluster_radius_m,
                "pixel_radius_m": request.pixel_radius_m,
            },
            "tracks": tracks,
            "temporal_history": history,
            "explanation": evolution.get("explanation"),
        }
        assessment_id = f"TEMP-{incident_id}"
        payload["assessment_id"] = assessment_id
        self.store.save(
            artifact_type="TEMPORAL_INTELLIGENCE",
            module="temporal_intelligence",
            artifact_id=assessment_id,
            incident_id=incident_id,
            assessment_id=assessment_id,
            track_id=payload.get("persistent_track_id"),
            payload=payload,
            observation_time=snapshots[-1].observed_at if snapshots else None,
        )
        return payload

    def _load_detections(
        self,
        request: TemporalRefreshRequest,
        incident_geometry: Any,
        center_lon: float,
        center_lat: float,
        as_of: datetime,
    ) -> tuple[list[Detection], list[str]]:
        if request.detections is not None:
            records = _explicit_detections(request.detections)
            flags = ["explicit_detection_payload"]
        else:
            records, flags = self.datasets.detections()
        if not records:
            return [], flags + ["no_detections_available"]
        start = as_of - timedelta(hours=request.history_hours)
        search_area = buffer_wgs84(incident_geometry, request.detection_buffer_km * 1000.0)
        selected = []
        for detection in records:
            if detection.acquired_at < start or detection.acquired_at > as_of:
                continue
            point = Point(detection.lon, detection.lat)
            if not search_area.contains(point):
                continue
            selected.append(detection)
        selected.sort(key=lambda item: (item.acquired_at, item.detection_id))
        return selected, flags

    def _build_snapshots(
        self,
        incident_id: str,
        detections: list[Detection],
        request: TemporalRefreshRequest,
    ) -> list[ClusterSnapshot]:
        if not detections:
            return []
        grouped: dict[datetime, list[Detection]] = {}
        for detection in detections:
            grouped.setdefault(_window_start(detection.acquired_at, request.window_minutes), []).append(detection)
        active: dict[str, ClusterSnapshot] = {}
        snapshots: list[ClusterSnapshot] = []
        for window_start in sorted(grouped):
            window_detections = grouped[window_start]
            clusters = cluster_points(
                [
                    {
                        "detection_id": detection.detection_id,
                        "lon": detection.lon,
                        "lat": detection.lat,
                        "acquired_at": detection.acquired_at,
                        "frp_mw": detection.frp_mw,
                    }
                    for detection in window_detections
                ],
                radius_m=request.cluster_radius_m,
                min_points=request.min_cluster_points,
            )
            by_id = {detection.detection_id: detection for detection in window_detections}
            candidates: list[ClusterSnapshot] = []
            for cluster in clusters:
                records = [by_id[item["detection_id"]] for item in cluster]
                geometry = convex_hull_or_buffer(
                    [(record.lon, record.lat) for record in records],
                    radius_m=request.pixel_radius_m,
                )
                lon, lat = geometry_centroid(geometry)
                frp_values = [record.frp_mw for record in records if record.frp_mw is not None and record.frp_mw >= 0]
                mean, med, maximum, total = _frp(frp_values)
                flags = []
                if not frp_values:
                    flags.append("missing_frp")
                candidates.append(
                    ClusterSnapshot(
                        window_start=window_start,
                        observed_at=max(record.acquired_at for record in records),
                        geometry=geometry,
                        centroid_lon=lon,
                        centroid_lat=lat,
                        detection_ids=sorted(record.detection_id for record in records),
                        detection_count=len(records),
                        unique_cells=sorted({grid_key(record.lon, record.lat) for record in records}),
                        frp_values=frp_values,
                        frp_mean=mean,
                        frp_median=med,
                        frp_max=maximum,
                        frp_total=total,
                        quality_flags=flags,
                    )
                )
            candidates.sort(key=lambda item: item.detection_ids[0] if item.detection_ids else "")
            previous = [snapshot for snapshot in active.values()]
            matches = _assignment(previous, candidates, request.association_threshold)
            matched_previous_indices = {value[0] for value in matches.values()}
            current_track_ids: set[str] = set()
            for current_index, candidate in enumerate(candidates):
                if current_index in matches:
                    previous_index, score = matches[current_index]
                    previous_snapshot = previous[previous_index]
                    candidate.track_id = previous_snapshot.track_id
                    candidate.association_score = round(score, 4)
                    gap_hours = abs((candidate.window_start - previous_snapshot.window_start).total_seconds()) / 3600.0
                    if gap_hours >= request.reactivation_gap_hours:
                        candidate.relationship = RELATIONSHIP_REACTIVATION
                    else:
                        candidate.relationship = RELATIONSHIP_CONTINUATION
                    # Detect merges: a current cluster overlapping several active
                    # tracks is labelled, but remains one persistent track.
                    overlapping = [
                        snapshot.track_id
                        for snapshot in previous
                        if snapshot.track_id
                        and snapshot.track_id != candidate.track_id
                        and intersection_over_union(
                            snapshot.geometry,
                            candidate.geometry,
                            anchor=(candidate.centroid_lon, candidate.centroid_lat),
                        )
                        >= 0.10
                    ]
                    if overlapping:
                        candidate.relationship = RELATIONSHIP_MERGED
                        candidate.parent_track_ids = sorted(
                            {candidate.track_id, *[item for item in overlapping if item]}
                        )
                else:
                    parent = self._split_parent(candidate, previous, matched_previous_indices, matches, request)
                    if parent:
                        candidate.relationship = RELATIONSHIP_SPLIT
                        candidate.parent_track_ids = [parent.track_id]
                        candidate.track_id = stable_track_id(incident_id, f"{parent.track_id}|{candidate.detection_ids[0]}")
                    else:
                        candidate.relationship = RELATIONSHIP_NEW
                        candidate.track_id = stable_track_id(incident_id, candidate.detection_ids[0])
                    candidate.association_score = 0.0
                if candidate.track_id in current_track_ids:
                    candidate.track_id = f"{candidate.track_id}-{len(current_track_ids) + 1}"
                current_track_ids.add(candidate.track_id or "")
                snapshots.append(candidate)
                if candidate.track_id:
                    active[candidate.track_id] = candidate
        # Expire tracks that have not been seen for 48 hours to avoid matching
        # unrelated new ignitions many days later.
        for track_id, snapshot in list(active.items()):
            if (snapshots[-1].window_start - snapshot.window_start).total_seconds() > 48 * 3600:
                active.pop(track_id, None)
        return snapshots

    @staticmethod
    def _split_parent(
        candidate: ClusterSnapshot,
        previous: list[ClusterSnapshot],
        matched_previous_indices: set[int],
        matches: dict[int, tuple[int, float]],
        request: TemporalRefreshRequest,
    ) -> ClusterSnapshot | None:
        for index, snapshot in enumerate(previous):
            if index not in matched_previous_indices:
                continue
            iou = intersection_over_union(snapshot.geometry, candidate.geometry, anchor=(candidate.centroid_lon, candidate.centroid_lat))
            distance = metric_distance_m(snapshot.centroid_lon, snapshot.centroid_lat, candidate.centroid_lon, candidate.centroid_lat)
            if iou >= 0.05 or distance <= request.cluster_radius_m:
                # A second current child of a previous snapshot already matched
                # to another child is a SPLIT event.
                return snapshot
        return None

    def _persist(self, incident_id: str, snapshots: list[ClusterSnapshot]) -> None:
        self.store.delete_many("TEMPORAL_SNAPSHOT", incident_id=incident_id)
        track_totals: dict[str, int] = {}
        track_first: dict[str, datetime] = {}
        track_last: dict[str, datetime] = {}
        for snapshot in snapshots:
            if not snapshot.track_id:
                continue
            track_totals[snapshot.track_id] = track_totals.get(snapshot.track_id, 0) + snapshot.detection_count
            track_first[snapshot.track_id] = min(track_first.get(snapshot.track_id, snapshot.observed_at), snapshot.observed_at)
            track_last[snapshot.track_id] = max(track_last.get(snapshot.track_id, snapshot.observed_at), snapshot.observed_at)
            self.store.save(
                artifact_type="TEMPORAL_SNAPSHOT",
                module="temporal_intelligence",
                artifact_id=snapshot.id,
                incident_id=incident_id,
                assessment_id=f"TEMP-{incident_id}",
                track_id=snapshot.track_id,
                payload=snapshot.to_payload(),
                generated_at=utc_now(),
                observation_time=snapshot.observed_at,
            )
        with self.database.transaction() as conn:
            for track_id, total in track_totals.items():
                conn.execute(
                    """INSERT OR REPLACE INTO temporal_tracks
                       (track_id,incident_id,first_detected_at,last_detected_at,status,detection_count,updated_at)
                       VALUES (?,?,?,?,?,?,?)""",
                    (
                        track_id,
                        incident_id,
                        track_first[track_id].isoformat(),
                        track_last[track_id].isoformat(),
                        "ACTIVE",
                        total,
                        utc_now().isoformat(),
                    ),
                )

    def _track_summaries(self, snapshots: list[ClusterSnapshot]) -> list[dict[str, Any]]:
        grouped: dict[str, list[ClusterSnapshot]] = {}
        for snapshot in snapshots:
            if snapshot.track_id:
                grouped.setdefault(snapshot.track_id, []).append(snapshot)
        summaries = []
        for track_id, values in grouped.items():
            values.sort(key=lambda item: item.window_start)
            first = values[0]
            last = values[-1]
            displacement = metric_distance_m(first.centroid_lon, first.centroid_lat, last.centroid_lon, last.centroid_lat)
            summaries.append(
                {
                    "persistent_track_id": track_id,
                    "first_detected_at": iso(first.observed_at),
                    "last_detected_at": iso(last.observed_at),
                    "snapshot_count": len(values),
                    "detection_count": sum(item.detection_count for item in values),
                    "latest_extent_area_km2": area_km2(last.geometry),
                    "centroid_displacement_m": round(displacement, 1),
                    "latest_relationship": last.relationship,
                    "relationships": [item.relationship for item in values],
                }
            )
        return sorted(summaries, key=lambda item: (-item["detection_count"], item["persistent_track_id"]))

    def latest(self, incident_id: str) -> dict[str, Any] | None:
        value = self.store.latest("TEMPORAL_INTELLIGENCE", incident_id=incident_id)
        return value["payload"] if value else None

    def history(self, incident_id: str) -> dict[str, Any]:
        snapshots = self.store.list("TEMPORAL_SNAPSHOT", incident_id=incident_id, limit=2000)
        track_rows = self.database.all(
            "SELECT * FROM temporal_tracks WHERE incident_id=? ORDER BY last_detected_at DESC",
            (incident_id,),
        )
        return {
            "incident_id": incident_id,
            "tracks": [dict(row) for row in track_rows],
            "snapshots": [item["payload"] | {"generated_at": iso(item["generated_at"])} for item in reversed(snapshots)],
            "disclaimer": "Estimated thermal footprints from satellite detections; not verified burned areas.",
        }
