"""Build retrospective targets from dated, independently mapped wildfire boundaries."""

from shapely import Point, STRtree
from shapely.geometry import shape

from ..ingestion.normalize import iso, timestamp
from .labels import REAL_FIRE


MATCH_FIELDS = ("dataset", "id", "label", "label_grade", "label_source",
                "incident_id", "acquired_at", "lon", "lat")


def match_wildfires(observations, features):
    incidents = []
    polygons = []
    for f in features:
        p = f["properties"]
        start = timestamp(p.get("incident_start"))
        end = timestamp(p.get("incident_end_exclusive"))
        if not start or not end or start >= end:
            continue
        polygons.append(shape(f["geometry"]))
        incidents.append((start, end, p))
    tree = STRtree(polygons)
    for row in observations:
        if row.get("weak_label") != "presumed_vegetation":
            continue
        at = row["acquired_at"]
        point = Point(row["lon"], row["lat"])
        matches = [p for i in sorted(tree.query(point, predicate="covered_by"))
                   for start, end, p in [incidents[i]] if start <= at < end]
        if len({p["activation"] for p in matches}) != 1:
            continue
        p = matches[0]
        yield dict(dataset="archive", id=row["id"], label=REAL_FIRE, label_grade="INCIDENT_MATCH",
                   label_source=f"{p['source']}!{p['member']}#feature={p['source_index']}",
                   incident_id=p["activation"], acquired_at=iso(at), lon=row["lon"], lat=row["lat"])
