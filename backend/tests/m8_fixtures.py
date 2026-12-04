"""SYNTHETIC fixtures for M8 tests. Not evidence of real aircraft performance or weather."""

from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

from app.core.contracts import (
    DataClassification, Depot, MissionRoute, Provenance, RouteSegment, SegmentKind, UAVProfile, Waypoint,
    WeatherSnapshot,
)
from app.core.geo import destination
from app.core.units import kmh_to_ms
from app.modules.weather.sampler import wind_vector

AS_OF = datetime(2026, 12, 1, 23, 0, tzinfo=timezone.utc)
LON0, LAT0 = 4.0, 36.7
TAS = kmh_to_ms(65.0)
PROV = Provenance(source="test-fixture")


def profile(**kw) -> UAVProfile:
    base = dict(model="Atlas-Recon-X1", max_battery_s=55 * 60.0, cruise_airspeed_ms=TAS, sensor_swath_m=450.0,
                max_sustained_wind_ms=kmh_to_ms(42.0), return_reserve_fraction=0.20, provenance=PROV)
    base.update(kw)
    return UAVProfile(**base)


def depot(depot_id="DEP-T", available=True, battery_pct=100.0, lon=LON0, lat=LAT0, **pkw) -> Depot:
    return Depot(depot_id=depot_id, name=depot_id, lon=lon, lat=lat, profile=profile(**pkw),
                 available=available, battery_pct=battery_pct, provenance=PROV)


def provider(speed_ms=0.0, from_deg=0.0, gust_ms=None, age_s=0.0, distance_m=1000.0):
    """Constant wind field. ``from_deg`` is meteorological FROM."""
    def p(lon, lat, as_of):
        frm = math.radians(from_deg)
        u, v = wind_vector(speed_ms, frm)
        return WeatherSnapshot(grid_id="FIX", grid_lon=lon, grid_lat=lat, query_lon=lon, query_lat=lat,
                               valid_at=as_of - timedelta(seconds=age_s), as_of=as_of, age_s=age_s,
                               distance_m=distance_m, wind_speed_ms=speed_ms, wind_from_rad=frm, u_ms=u, v_ms=v,
                               gust_ms=gust_ms, data_classification=DataClassification.SYNTHETIC,
                               provenance=PROV, quality_flags=["TEST_FIXTURE"])
    return p


def no_weather(lon, lat, as_of):
    return None


def out_and_back(d: Depot, course_deg=0.0, dist_m=5000.0, survey_m=0.0, survey_course_deg=90.0) -> MissionRoute:
    """depot -> point at course/dist -> optional survey leg -> straight back."""
    a = Waypoint(lon=d.lon, lat=d.lat)
    blon, blat = destination(d.lon, d.lat, math.radians(course_deg), dist_m)
    b = Waypoint(lon=blon, lat=blat)
    segs = [RouteSegment(index=0, kind=SegmentKind.OUTBOUND, start=a, end=b)]
    end = b
    if survey_m:
        clon, clat = destination(blon, blat, math.radians(survey_course_deg), survey_m)
        end = Waypoint(lon=clon, lat=clat)
        segs.append(RouteSegment(index=1, kind=SegmentKind.SURVEY, start=b, end=end))
    segs.append(RouteSegment(index=len(segs), kind=SegmentKind.RETURN, start=end, end=a))
    return MissionRoute(generated_at=AS_OF, provenance=PROV, data_classification=DataClassification.SIMULATED,
                        model_version="test", config_version="test", route_id="R-TEST", incident_id="INC-T",
                        depot_id=d.depot_id, segments=segs)
