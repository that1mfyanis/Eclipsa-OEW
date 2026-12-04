from __future__ import annotations

import json
import urllib.parse
import urllib.request
from typing import Any, Protocol

from shapely.geometry import Point

from .database import Database
from .schemas import ProtectedZoneInput, Severity, utc_now
from .spatial import buffer_point_wgs84, geojson_from_geometry, geometry_from_geojson


class ProtectedZoneService:
    def __init__(self, database: Database):
        self.database = database

    def create(self, zone: ProtectedZoneInput, *, point_buffer_m: float | None = None) -> dict[str, Any]:
        geometry = geometry_from_geojson(zone.geometry, allowed={"Point", "Polygon", "MultiPolygon"})
        if isinstance(geometry, Point):
            if not point_buffer_m or point_buffer_m <= 0:
                raise ValueError("Point zones require a positive point_buffer_m")
            geometry = buffer_point_wgs84(geometry.x, geometry.y, point_buffer_m)
        now = utc_now().isoformat()
        with self.database.transaction() as conn:
            conn.execute(
                """INSERT INTO protected_zones
                   (id,name,category,geometry_json,criticality,population_estimate,source,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (zone.id, zone.name, zone.category, json.dumps(geojson_from_geometry(geometry)), zone.criticality, zone.population_estimate, zone.source, now, now),
            )
        return self.get(zone.id)

    def update(self, zone_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        existing = self.get(zone_id)
        merged = {**existing, **patch, "id": zone_id}
        geometry = geometry_from_geojson(merged["geometry"], allowed={"Polygon", "MultiPolygon"})
        criticality = Severity(merged["criticality"])
        with self.database.transaction() as conn:
            conn.execute(
                """UPDATE protected_zones SET name=?,category=?,geometry_json=?,criticality=?,population_estimate=?,source=?,updated_at=?
                   WHERE id=?""",
                (merged["name"], merged["category"], json.dumps(geojson_from_geometry(geometry)), criticality, merged.get("population_estimate"), merged["source"], utc_now().isoformat(), zone_id),
            )
        return self.get(zone_id)

    def delete(self, zone_id: str) -> None:
        if not self.database.execute("DELETE FROM protected_zones WHERE id=?", (zone_id,)):
            raise KeyError(f"Protected zone not found: {zone_id}")

    def get(self, zone_id: str) -> dict[str, Any]:
        row = self.database.one("SELECT * FROM protected_zones WHERE id=?", (zone_id,))
        if not row:
            raise KeyError(f"Protected zone not found: {zone_id}")
        return self._row(row)

    def list(self) -> list[dict[str, Any]]:
        return [self._row(row) for row in self.database.all("SELECT * FROM protected_zones ORDER BY id")]

    def import_geojson(self, collection: dict[str, Any], *, source: str = "geojson-import") -> dict[str, Any]:
        if collection.get("type") != "FeatureCollection" or not isinstance(collection.get("features"), list):
            raise ValueError("Expected a GeoJSON FeatureCollection")
        imported, errors = [], []
        for index, feature in enumerate(collection["features"]):
            properties = feature.get("properties") or {}
            try:
                zone = ProtectedZoneInput(
                    id=str(properties.get("id") or properties.get("zone_id")),
                    name=properties["name"],
                    category=properties["category"],
                    geometry=feature["geometry"],
                    criticality=properties.get("criticality") or properties.get("priority") or "INFO",
                    population_estimate=properties.get("population_estimate"),
                    source=properties.get("source", source),
                )
                imported.append(self.create(zone, point_buffer_m=properties.get("buffer_m")))
            except Exception as exc:
                errors.append({"feature_index": index, "error": str(exc)})
        return {"imported": imported, "errors": errors}

    def export_geojson(self) -> dict[str, Any]:
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "id": zone["id"],
                    "geometry": zone["geometry"],
                    "properties": {key: value for key, value in zone.items() if key != "geometry"},
                }
                for zone in self.list()
            ],
        }

    def import_overpass(self, payload: dict[str, Any], *, point_buffer_m: float = 500) -> dict[str, Any]:
        imported, errors = [], []
        for element in payload.get("elements", []):
            try:
                tags = element.get("tags") or {}
                geometry_data: dict[str, Any]
                buffer_m = None
                if element.get("type") == "node":
                    geometry_data = {"type": "Point", "coordinates": [element["lon"], element["lat"]]}
                    buffer_m = point_buffer_m
                else:
                    coordinates = [[item["lon"], item["lat"]] for item in element.get("geometry", [])]
                    if len(coordinates) < 4 or coordinates[0] != coordinates[-1]:
                        raise ValueError("OSM way is not a closed polygon")
                    geometry_data = {"type": "Polygon", "coordinates": [coordinates]}
                category = _osm_category(tags)
                zone = ProtectedZoneInput(
                    id=f"OSM-{element['type']}-{element['id']}",
                    name=tags.get("name") or f"OSM {category} {element['id']}",
                    category=category,
                    geometry=geometry_data,
                    criticality=_osm_criticality(category),
                    population_estimate=_parse_population(tags.get("population")),
                    source=f"OpenStreetMap/{element['type']}/{element['id']}",
                )
                imported.append(self.create(zone, point_buffer_m=buffer_m))
            except Exception as exc:
                errors.append({"element": element.get("id"), "error": str(exc)})
        return {"imported": imported, "errors": errors, "source": "OpenStreetMap Overpass"}

    @staticmethod
    def _row(row: Any) -> dict[str, Any]:
        return {
            "id": row["id"], "name": row["name"], "category": row["category"],
            "geometry": json.loads(row["geometry_json"]), "criticality": row["criticality"],
            "population_estimate": row["population_estimate"], "source": row["source"],
            "created_at": row["created_at"], "updated_at": row["updated_at"],
        }


class OverpassZoneImporter:
    """Optional bounded OSM point/polygon discovery for supported categories."""

    TAGS = {
        "hospital": '["amenity"="hospital"]',
        "school": '["amenity"="school"]',
        "village": '["place"="village"]',
        "city": '["place"="city"]',
        "protected_area": '["boundary"="protected_area"]',
        "industrial": '["landuse"="industrial"]',
    }

    def __init__(self, endpoint: str, timeout_seconds: float = 25):
        self.endpoint = endpoint
        self.timeout_seconds = timeout_seconds

    def query(self, south: float, west: float, north: float, east: float, categories: list[str]) -> dict[str, Any]:
        if north <= south or east <= west:
            raise ValueError("Invalid bounding box")
        selectors = []
        for category in categories:
            tag = self.TAGS.get(category)
            if not tag:
                raise ValueError(f"Unsupported Overpass category: {category}")
            selectors.extend([f"node{tag}({south},{west},{north},{east});", f"way{tag}({south},{west},{north},{east});"])
        query = "[out:json][timeout:20];(" + "".join(selectors) + ");out center tags geom;"
        request = urllib.request.Request(self.endpoint, data=urllib.parse.urlencode({"data": query}).encode(), headers={"User-Agent": "Eclipsa-P2P3/0.1"})
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            return json.load(response)


class PopulationProvider(Protocol):
    """Future WorldPop/operator provider boundary. Implementations may return None, never invented values."""

    def population_for_geometry(self, geometry: dict[str, Any]) -> int | None: ...


def _osm_category(tags: dict[str, str]) -> str:
    if tags.get("amenity") == "hospital":
        return "HOSPITAL"
    if tags.get("amenity") == "school":
        return "SCHOOL"
    if tags.get("place") in {"city", "village"}:
        return tags["place"].upper()
    if tags.get("boundary") == "protected_area":
        return "NATURAL_PROTECTED_AREA"
    if tags.get("landuse") == "industrial":
        return "INDUSTRIAL_FACILITY"
    return "CRITICAL_INFRASTRUCTURE"


def _osm_criticality(category: str) -> Severity:
    return Severity.CRITICAL if category == "HOSPITAL" else Severity.HIGH


def _parse_population(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        parsed = int(value.replace(",", "").replace(" ", ""))
        return parsed if parsed >= 0 else None
    except ValueError:
        return None

