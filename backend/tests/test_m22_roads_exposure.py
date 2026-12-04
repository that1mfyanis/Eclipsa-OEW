"""M22 road data and road_fire_exposure_analyzer: explicit statuses, forecast exposure is never turned into
a damage or closure claim, and missing forecasts stay UNKNOWN."""

import pytest

from app.modules.medical import synthetic as syn
from app.modules.medical.contracts import ForecastResult, ForecastStatus, RecordClass, RoadExposureStatus as RS
from app.modules.medical.road_fire_exposure_analyzer import RoadFireExposureAnalyzer
from app.modules.medical.roads import (RoadDataError, RoadNetworkRegistry, load_network_geojson, node_key,
                                       parse_maxspeed)
from m22_fixtures import MIN, T0, lonlat, network, network_fc, synthetic_forecast, view

STEPS = [(30, (-300, -250, 700, 250), (-400, -350, 1100, 350)),
         (60, (-300, -250, 1100, 350), (-500, -400, 2100, 500))]


@pytest.fixture(scope="module")
def demo_net():
    return load_network_geojson(syn.road_network_geojson())


def osm_fc(features):
    return {"type": "FeatureCollection", "metadata": {"data_classification": "REAL", "network_id": "osm-extract",
                                                      "source": "OpenStreetMap contributors (ODbL), test extract"},
            "features": [{"type": "Feature", "geometry": g, "properties": p} for p, g in features]}


def line(*pts):
    return {"type": "LineString", "coordinates": [lonlat(*p) for p in pts]}


# ----------------------------------------------------------------------------- loading
def test_loader_requires_a_declared_classification_and_source():
    fc = network_fc([("A", [(0, 0), (1000, 0)], {"speed_kmh": 50})])
    for meta, code in (({}, "METADATA_DATA_CLASSIFICATION_REQUIRED"),
                       ({"data_classification": "ESTIMATED", "network_id": "n", "source": "s"},
                        "METADATA_DATA_CLASSIFICATION_REQUIRED"),
                       ({"data_classification": "REAL", "network_id": "n"}, "METADATA_SOURCE_REQUIRED")):
        with pytest.raises(RoadDataError, match=code):
            load_network_geojson({**fc, "metadata": meta})
    with pytest.raises(RoadDataError, match="NOT_A_GEOJSON_FEATURE_COLLECTION"):
        load_network_geojson([])


def test_osm_tags_are_interpreted_without_inventing_values():
    net = load_network_geojson(osm_fc([
        ({"@id": "way/1", "highway": "primary", "maxspeed": "50 mph", "oneway": "-1"}, line((0, 0), (1000, 0))),
        ({"@id": "way/2", "highway": "footway"}, line((0, 100), (1000, 100))),
        ({"@id": "way/3", "highway": "residential", "access": "private"}, line((0, 200), (1000, 200))),
        ({"@id": "way/4", "highway": "tertiary", "maxspeed": "DZ:urban"}, line((0, 300), (1000, 300))),
        ({"@id": "way/5", "highway": "motorway"}, line((0, 400), (1000, 400))),
        ({"@id": "way/6", "highway": "unclassified", "junction": "roundabout"}, line((0, 500), (500, 600), (1000, 500))),
        ({"@id": "way/7", "highway": "secondary", "oneway": "reversible"}, line((0, 700), (1000, 700))),
        ({"highway": "primary"}, line((0, 800), (1000, 800))),
        ({"@id": "way/9", "highway": "primary"}, {"type": "Point", "coordinates": lonlat(0, 900)}),
    ]))
    s = net.segments
    assert sorted(s) == ["way/1", "way/3", "way/4", "way/5", "way/6", "way/7"]
    assert s["way/1"].speed_kmh == pytest.approx(80.4672) and s["way/1"].oneway is True
    assert s["way/1"].from_node == node_key(*lonlat(1000, 0))           # oneway=-1: geometry reversed
    assert s["way/3"].restrictions == ["PRIVATE_ACCESS"]
    assert s["way/4"].speed_kmh is None and s["way/4"].speed_source is None   # symbolic limit stays unknown
    assert s["way/5"].oneway is True and s["way/6"].oneway is True           # implied by motorway / roundabout
    assert s["way/7"].oneway is False and "ONEWAY_CONDITIONAL" in s["way/7"].restrictions
    assert all(x.record_classification == RecordClass.REAL for x in s.values())
    rep = net.report
    assert rep["skipped"] == {"GEOMETRY_NOT_LINEAR": 1, "NON_MOTOR_HIGHWAY": 1, "SEGMENT_ID_MISSING_OR_INVALID": 1}
    assert parse_maxspeed("none") is None and parse_maxspeed("walk") is None and parse_maxspeed("60") == 60.0


def test_lines_are_split_at_shared_vertices():
    net = network([("A", [(0, 0), (1000, 0), (2000, 0)], {"speed_kmh": 50}),
                   ("B", [(1000, -1000), (1000, 0), (1000, 1000)], {"speed_kmh": 50})])
    assert sorted(net.segments) == ["A:0", "A:1", "B:0", "B:1"] and net.report["junction_splits"] == 2
    assert sorted(net.segments_at(node_key(*lonlat(1000, 0)))) == ["A:0", "A:1", "B:0", "B:1"]


def test_registry_never_mixes_real_and_synthetic_networks(demo_net):
    reg = RoadNetworkRegistry()
    reg.add(demo_net)
    area = demo_net.bounds
    assert [n.network_id for n in reg.for_area(RecordClass.SYNTHETIC, area)] == [syn.NETWORK_ID]
    assert reg.for_area(RecordClass.REAL, area) == []


# ----------------------------------------------------------------------------- exposure statuses
def test_exposure_statuses_and_timing(demo_net):
    an = RoadFireExposureAnalyzer(demo_net, view(synthetic_forecast(STEPS)))
    e = an.segment("RN-A-03")
    assert e.status == RS.INSPECTION_REQUIRED and e.in_observed_perimeter is True
    assert "SEGMENT_INTERSECTS_CURRENT_OBSERVED_PERIMETER_CONDITION_UNKNOWN" in e.reasons
    e = an.segment("RN-A-04")
    assert e.status == RS.FORECAST_FIRE_EXPOSED
    assert e.first_forecast_exposure_at == T0 + 30 * MIN and e.earliest_possible_arrival_at == T0
    assert e.first_envelope_exposure_at == T0 + 30 * MIN and e.earliest_possible_envelope_arrival_at == T0
    assert an.segment("RL-3-01").status == RS.FORECAST_FIRE_EXPOSED
    e = an.segment("RL-4-02")
    assert e.status == RS.FORECAST_POTENTIAL_DISRUPTION and e.first_forecast_exposure_at is None
    assert e.first_envelope_exposure_at == T0 + 60 * MIN and e.earliest_possible_envelope_arrival_at == T0 + 30 * MIN
    assert e.reasons[0].startswith("ONLY_UNCERTAINTY_ENVELOPE_REACHES_SEGMENT_BY:")
    for sid in ("RN-N-02", "RL-2-02", "RN-A-01"):
        e = an.segment(sid)
        assert e.status == RS.NO_MODELED_FORECAST_EXPOSURE
        assert e.reasons == ["NO_MODELED_GEOMETRY_REACHES_SEGMENT_WITHIN_HORIZON"]
    assert an.blocked_ids() == {"RN-A-03"}
    assert {"RN-A-04", "RL-3-01", "RL-3-02", "RL-4-02"} <= an.forecast_exposed_ids()
    assert "RN-N-02" not in an.forecast_exposed_ids()


def test_forecast_exposure_is_never_a_damage_or_closure_claim(demo_net):
    an = RoadFireExposureAnalyzer(demo_net, view(synthetic_forecast(STEPS)))
    for sid in demo_net.segments:
        e = an.segment(sid)
        assert e.status not in (RS.CONFIRMED_CLOSED, RS.CONFIRMED_DAMAGED) and e.closure is None
        assert e.damage_assessment == "NOT_ASSESSED_NO_VALIDATED_IMPACT_MODEL"
        assert e.forecast_id is not None


def test_closures_need_verification_to_be_confirmed(demo_net):
    overlay = {"RN-N-03": {"status": "DAMAGED", "verified": True, "source": "scenario-event:EVT-9"},
               "RN-S-02": {"status": "CLOSED", "verified": True, "source": "scenario-event:EVT-8"},
               "RN-S-01": {"status": "CLOSED", "verified": False, "source": "unconfirmed-report"}}
    an = RoadFireExposureAnalyzer(demo_net, view(synthetic_forecast(STEPS)), overlay)
    assert an.segment("RN-N-03").status == RS.CONFIRMED_DAMAGED
    assert an.segment("RN-S-02").status == RS.CONFIRMED_CLOSED
    e = an.segment("RN-S-01")
    assert e.status == RS.INSPECTION_REQUIRED and e.reasons[0] == "UNVERIFIED_CLOSED_REPORT:unconfirmed-report"
    assert an.blocked_ids() == {"RN-A-03", "RN-N-03", "RN-S-02"}       # an unverified report blocks nothing
    assert {x.segment_id for x in an.area(demo_net.bounds)} == set(demo_net.segments)


def test_dataset_closures_keep_their_verification_state():
    net = network([("C1", [(5000, 5000), (6000, 5000)], {"speed_kmh": 50, "closure_status": "closed",
                                                         "closure_source": "dataset", "closure_verified": True}),
                   ("C2", [(5000, 6000), (6000, 6000)], {"speed_kmh": 50, "closure_status": "DAMAGED"})])
    an = RoadFireExposureAnalyzer(net, view(synthetic_forecast(STEPS)))
    assert an.segment("C1").status == RS.CONFIRMED_CLOSED and an.segment("C1").closure["origin"] == "ROAD_DATASET"
    assert an.segment("C2").status == RS.INSPECTION_REQUIRED
    with pytest.raises(RoadDataError, match="NO_USABLE_SEGMENT"):
        network([("C3", [(0, 0), (1, 0)], {"closure_status": "MAYBE"})])


def test_without_a_forecast_exposure_is_unknown_but_current_fire_and_buffer_still_count(demo_net):
    none = ForecastResult(status=ForecastStatus.UNAVAILABLE, reasons=["ESSENTIAL_INPUT_MISSING:WIND_SPEED_AND_DIRECTION"])
    an = RoadFireExposureAnalyzer(demo_net, view(none))
    assert an.segment("RN-N-02").status == RS.UNKNOWN and an.segment("RN-N-02").reasons == ["NO_USABLE_FIRE_FORECAST"]
    assert an.segment("RN-A-03").status == RS.INSPECTION_REQUIRED
    assert an.forecast_exposed_ids() == set()
    buf = RoadFireExposureAnalyzer(demo_net, view(none, buffer_m=500))
    e = buf.segment("RL-3-02")                 # 400 m east of the observed perimeter
    assert e.status == RS.FORECAST_POTENTIAL_DISRUPTION and e.reasons == ["SEGMENT_IN_MODELED_EXCLUSION_BUFFER"]
    assert "RL-3-02" in buf.blocked_ids() and "RL-3-02" not in an.blocked_ids()


def test_a_stale_forecast_is_marked_on_every_segment(demo_net):
    stale = synthetic_forecast(STEPS, as_of=T0 + 61 * MIN)
    assert stale.status == ForecastStatus.STALE_DATA
    an = RoadFireExposureAnalyzer(demo_net, view(stale))
    assert all("FORECAST_STALE" in an.segment(s).reasons for s in ("RN-A-04", "RN-N-02", "RN-A-03"))
