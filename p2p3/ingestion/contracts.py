"""Physical schemas for the M0 v1 Parquet exports, including empty tables."""

import pyarrow as pa


VERSION = "m0.1"
FILES = {
    "detections": "firms_thermal_detections_15000.csv",
    "events": "eonet_curated_events_5000.json",
    "weather": "wind_and_terrain_grid_6000.csv",
    "assets": "geofences_and_uav_depots.json",
}
FIRMS = "detection_id latitude longitude acq_time frp_mw confidence satellite daynight".split()
WEATHER = ("grid_id lat lon timestamp wind_speed_kmh wind_bearing_deg "
           "terrain_slope_deg fuel_dryness_index").split()
DEFAULT_BBOX = (-9.0, 18.0, 12.0, 38.0)

S, F, I, B = pa.string(), pa.float64(), pa.int64(), pa.bool_()
T = pa.timestamp("us", tz="UTC")


def required(name, dtype):
    return pa.field(name, dtype, nullable=False)


def struct(names):
    return pa.struct([(name, S) for name in names])


META = [
    required("scenario_id", S), required("revision", I), ("as_of", T), ("generated_at", T),
    required("source", S), required("provenance", pa.struct([
        required("file", S), required("collection", S), required("row", I)])),
    required("quality_flags", pa.list_(S)), required("model_version", S),
]
SCHEMAS = {
    "detections": pa.schema([
        required("id", S), required("lat", F), required("lon", F), required("acquired_at", T),
        ("frp_mw", F), ("confidence_raw", S), ("confidence_level", S), ("satellite", S),
        ("sensor", S), ("daynight", S), ("scan_m", F), ("track_m", F), required("synthetic", B),
        required("raw", struct(FIRMS)), *META]),
    "events": pa.schema([
        required("id", S), required("title", S), required("categories", pa.list_(struct(["id", "title"]))),
        ("sources", pa.list_(struct(["id", "url"]))), ("closed", T), *META]),
    "weather": pa.schema([
        required("grid_id", S), required("lat", F), required("lon", F), required("valid_at", T),
        required("wind_speed_kmh", F), required("wind_from_deg", F), ("slope_deg", F),
        ("dryness", F), ("aspect_deg", F), ("gust_kmh", F), ("altitude_m", F), ("fuel_class", S),
        ("forecast_provenance", S), required("raw", struct(WEATHER)), *META]),
}
