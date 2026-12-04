from __future__ import annotations

import heapq
import json
import math
import uuid
from datetime import datetime, timedelta
from typing import Any

from shapely import transform as shapely_transform
from shapely.geometry import box
from shapely.ops import unary_union

from .config import SpreadSettings
from .database import Database
from .landcover import ConstantFuelProvider, FuelProvider
from .schemas import GeometryProvenance, Projection, Scenario, SimulationRequest, WeatherRecord, utc_now
from .spatial import angular_alignment, bearing_deg, geojson_from_geometry, geometry_from_geojson, local_transformers
from .weather import interpolate_weather


class SimulationLimitExceeded(RuntimeError):
    pass


class PropagationEngine:
    def __init__(self, database: Database, settings: SpreadSettings, *, max_cells: int = 25_000):
        self.database = database
        self.settings = settings
        self.max_cells = max_cells

    def run(self, request: SimulationRequest, fuel_provider: FuelProvider | None = None) -> list[Projection]:
        incident = self.database.one("SELECT * FROM incidents WHERE id=?", (request.incident_id,))
        if not incident:
            raise KeyError(f"Incident not found: {request.incident_id}")
        initial_wgs = geometry_from_geojson(json.loads(incident["observed_geometry_json"]), allowed={"Polygon", "MultiPolygon"})
        forward, inverse = local_transformers(initial_wgs)
        initial = shapely_transform(initial_wgs, forward, interleaved=False)
        fuel_provider = fuel_provider or ConstantFuelProvider(request.default_fuel)
        run_id = str(uuid.uuid4())
        started = utc_now()
        request_json = request.model_dump_json()
        uncertainty = {
            "kind": "scenario-envelope",
            "not_probability": True,
            "statement": "Directional planning MVP; coefficients are not scientifically calibrated.",
        }
        with self.database.transaction() as conn:
            conn.execute(
                "INSERT INTO simulation_runs(id,incident_id,started_at,status,request_json,uncertainty_json) VALUES (?,?,?,?,?,?)",
                (run_id, request.incident_id, started.isoformat(), "RUNNING", request_json, json.dumps(uncertainty)),
            )
        projections: list[Projection] = []
        try:
            for scenario in request.scenarios:
                arrivals, fuel_counts = self._simulate(initial, inverse, request, scenario, fuel_provider)
                projections.extend(
                    self._build_projections(run_id, incident, initial, inverse, arrivals, fuel_counts, request, scenario, uncertainty)
                )
            with self.database.transaction() as conn:
                for projection in projections:
                    conn.execute(
                        """INSERT INTO projections
                           (run_id,incident_id,scenario,timestamp,horizon_minutes,geometry_json,weather_inputs_json,
                            fuel_assumptions_json,simulation_parameters_json,uncertainty_json,provenance)
                           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                        (
                            run_id,
                            projection.incident_id,
                            projection.scenario,
                            projection.timestamp.isoformat(),
                            projection.horizon_minutes,
                            json.dumps(projection.geometry.model_dump()),
                            json.dumps(projection.weather_inputs),
                            json.dumps(projection.fuel_assumptions),
                            json.dumps(projection.simulation_parameters),
                            json.dumps(projection.uncertainty),
                            projection.provenance,
                        ),
                    )
                conn.execute(
                    "UPDATE simulation_runs SET status='COMPLETED',completed_at=? WHERE id=?", (utc_now().isoformat(), run_id)
                )
            return projections
        except Exception:
            self.database.execute(
                "UPDATE simulation_runs SET status='FAILED',completed_at=? WHERE id=?", (utc_now().isoformat(), run_id)
            )
            raise

    def _simulate(
        self,
        initial: Any,
        inverse: Any,
        request: SimulationRequest,
        scenario: Scenario,
        fuel_provider: FuelProvider,
    ) -> tuple[dict[tuple[int, int], int], dict[str, int]]:
        size = self.settings.cell_size_m
        step = self.settings.step_minutes
        minx, miny, maxx, maxy = initial.bounds
        seeds: list[tuple[int, int]] = []
        for ix in range(math.floor(minx / size), math.floor(maxx / size) + 1):
            for iy in range(math.floor(miny / size), math.floor(maxy / size) + 1):
                if box(ix * size, iy * size, (ix + 1) * size, (iy + 1) * size).intersects(initial):
                    seeds.append((ix, iy))
        arrivals = {cell: 0 for cell in seeds}
        queue = [(0, ix, iy) for ix, iy in seeds]
        heapq.heapify(queue)
        fuel_counts: dict[str, int] = {}
        directions = ((-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1))
        while queue:
            minute, ix, iy = heapq.heappop(queue)
            if arrivals.get((ix, iy)) != minute or minute >= self.settings.max_horizon_minutes:
                continue
            for dx, dy in directions:
                target = (ix + dx, iy + dy)
                x = (target[0] + 0.5) * size
                y = (target[1] + 0.5) * size
                lon, lat = inverse(x, y)
                fuel = fuel_provider.classify(lon, lat).upper()
                fuel_counts[fuel] = fuel_counts.get(fuel, 0) + 1
                if fuel == "WATER":
                    continue
                weather = interpolate_weather(request.weather, lat, lon)
                terrain = _nearest_terrain(request, lat, lon)
                ros = self._rate_of_spread(request, scenario, fuel, weather, terrain, bearing_deg(dx, dy))
                distance = size * math.hypot(dx, dy)
                arrival = math.ceil((minute + distance / ros) / step) * step
                if arrival > self.settings.max_horizon_minutes or arrival >= arrivals.get(target, 10**9):
                    continue
                arrivals[target] = arrival
                heapq.heappush(queue, (arrival, *target))
                if len(arrivals) > self.max_cells:
                    raise SimulationLimitExceeded(f"Simulation exceeded safe cell limit ({self.max_cells})")
        return arrivals, fuel_counts

    def _rate_of_spread(
        self,
        request: SimulationRequest,
        scenario: Scenario,
        fuel: str,
        weather: WeatherRecord,
        terrain: Any,
        movement_bearing: float,
    ) -> float:
        base = request.hypothetical_base_ros_m_min or self.settings.base_ros_m_min.get(fuel, self.settings.base_ros_m_min["UNKNOWN"])
        dryness = 0.4 + 1.2 * request.dryness_index
        # Missing variables use a documented neutral multiplier; no measurement is imputed.
        temperature = 1.0 if weather.temperature_c is None else min(1.4, max(0.7, 1 + (weather.temperature_c - 20) * 0.012))
        humidity = 1.0 if weather.relative_humidity_pct is None else min(1.4, max(0.45, 1.25 - weather.relative_humidity_pct * 0.009))
        rain = 1.0 if weather.precipitation_mm is None else 1 / (1 + 0.8 * weather.precipitation_mm)
        wind = 1.0
        if weather.wind_direction_to_deg is not None and weather.wind_speed_kmh is not None:
            alignment = angular_alignment(movement_bearing, weather.wind_direction_to_deg)
            wind = min(4.0, max(0.25, math.exp(self.settings.wind_coefficient * weather.wind_speed_kmh * alignment)))
        slope_factor = 1.0
        if terrain and terrain.slope_deg and terrain.aspect_deg is not None:
            uphill = (terrain.aspect_deg + 180) % 360
            alignment = angular_alignment(movement_bearing, uphill)
            slope_factor = min(3.0, max(0.4, math.exp(self.settings.slope_coefficient * terrain.slope_deg * alignment)))
        result = base * self.settings.scenario_multipliers[scenario] * dryness * temperature * humidity * rain * wind * slope_factor
        return max(self.settings.minimum_ros_m_min, result)

    def _build_projections(
        self,
        run_id: str,
        incident: Any,
        initial: Any,
        inverse: Any,
        arrivals: dict[tuple[int, int], int],
        fuel_counts: dict[str, int],
        request: SimulationRequest,
        scenario: Scenario,
        uncertainty: dict[str, Any],
    ) -> list[Projection]:
        size = self.settings.cell_size_m
        observed_at = datetime.fromisoformat(incident["observed_at"].replace("Z", "+00:00"))
        output: list[Projection] = []
        for minute in range(self.settings.step_minutes, self.settings.max_horizon_minutes + 1, self.settings.step_minutes):
            cells = [box(ix * size, iy * size, (ix + 1) * size, (iy + 1) * size) for (ix, iy), arrival in arrivals.items() if arrival <= minute]
            metric_geometry = unary_union([initial, *cells])
            wgs = shapely_transform(metric_geometry, inverse, interleaved=False)
            weather_inputs = {
                "classification": str(request.weather[0].classification),
                "sample_count": len(request.weather),
                "sources": sorted({record.source for record in request.weather}),
                "wind_direction_semantics": "input FROM; propagation converted to TO",
                "missing_fields": sorted({field for record in request.weather for field in record.missing_fields}),
                "missing_environment_policy": "neutral multiplier 1.0; no measurement imputed",
            }
            output.append(
                Projection(
                    incident_id=request.incident_id,
                    run_id=run_id,
                    scenario=scenario,
                    timestamp=observed_at + timedelta(minutes=minute),
                    horizon_minutes=minute,
                    geometry=geojson_from_geometry(wgs),
                    weather_inputs=weather_inputs,
                    fuel_assumptions={"default": request.default_fuel, "sampled_cell_counts": fuel_counts, "dryness_index": request.dryness_index},
                    simulation_parameters={
                        "cell_size_m": size,
                        "time_step_minutes": self.settings.step_minutes,
                        "scenario_multiplier": self.settings.scenario_multipliers[scenario],
                        "hypothetical_base_ros_m_min": request.hypothetical_base_ros_m_min,
                    },
                    uncertainty=uncertainty,
                    provenance=GeometryProvenance.SIMULATED,
                )
            )
        return output


def _nearest_terrain(request: SimulationRequest, latitude: float, longitude: float) -> Any:
    if not request.terrain:
        return None
    return min(request.terrain, key=lambda value: (value.latitude - latitude) ** 2 + (value.longitude - longitude) ** 2)

