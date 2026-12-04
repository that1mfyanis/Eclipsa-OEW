from p2p3.datasets import DatasetImporter, parse_timestamp


def test_timestamp_formats_are_normalized_to_utc():
    assert parse_timestamp("2026-11-30T17:11:39Z").utcoffset().total_seconds() == 0
    assert parse_timestamp("2026/11/30 19:13:05").utcoffset().total_seconds() == 0
    assert parse_timestamp("1796083200").year >= 2026


def test_supplied_dataset_validation_and_coordinate_contract(service):
    report = DatasetImporter(service.database, "Desktop/track2_earthwatch").validate_all()
    assert report["firms"]["rows"] == 15205
    assert report["firms"]["rejected"] == 440
    assert report["weather_grid"]["valid"] == 6000
    assert report["eonet"]["wildfire_events"] == 1288
    assert report["geofences"]["valid"] == 4
    assert "[latitude,longitude]" in report["geofences"]["coordinate_order"]


def test_geofence_import_swaps_latitude_longitude(service):
    importer = DatasetImporter(service.database, "Desktop/track2_earthwatch")
    result = importer.import_geofences()
    assert result["imported"] == 4
    zone = service.zones.get("GF-01")
    first = zone["geometry"]["coordinates"][0][0]
    assert first == (4.35, 36.7) or first == [4.35, 36.7]
    assert zone["population_estimate"] is None

