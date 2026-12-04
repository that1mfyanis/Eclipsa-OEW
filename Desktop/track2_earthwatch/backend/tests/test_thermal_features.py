import csv
import json
import unittest
from contextlib import ExitStack
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pyarrow.parquet as pq

from backend.app.modules.classification.__main__ import (
    CATEGORIES, NUMERIC, build, eonet_features, export_model_splits, review, split_for)
from backend.app.modules.classification.behaviour import (
    Neighbourhood, StationarySourceAnomalyDetector, behaviour)
from backend.app.modules.classification.clustering import snapshot_clusters
from backend.app.modules.classification.providers import (
    DatedGeometry, FlareInventory, RegionalCalendar, StationSeries, WorldCover, humidity_change)
from backend.app.modules.classification.sources import read_archive
from backend.app.modules.ingestion.export import run
from backend.tests.test_ingestion import fixture, E


T = datetime(2024, 8, 1, 12, tzinfo=UTC)


def obs(at=T, lon=4, lat=36, frp=10., sat="VIIRS_SNPP", rid="target"):
    return dict(id=rid, acquired_at=at, lat=lat, lon=lon, frp_mw=frp, satellite=sat, daynight="D",
                sensor="VIIRS" if sat.startswith("VIIRS") else "MODIS")


def features(rows, target, usable=None):
    return behaviour(Neighbourhood(rows), target, StationarySourceAnomalyDetector(), True, usable)


def polygon(**props):
    return dict(type="Feature", geometry={"type":"Polygon","coordinates":[
        [[3,35],[5,35],[5,37],[3,37],[3,35]]]}, properties={
            "source":"test", "available_at":"2024-07-31T15:00Z", "valid_at":"2024-07-30T12:00Z", **props})


class BehaviourTests(unittest.TestCase):
    def test_recurrence_uses_observed_days_and_preserves_unknown_coverage(self):
        target = obs()
        hist = [obs(T-timedelta(days=i), frp=10+(i%3)) for i in range(1,20,2)]
        days = {(T.date()-date(1970,1,1)).days-i for i in range(1,22)}
        full = features([*hist,target], target, days)
        rare = features([hist[0],target], target, days)
        self.assertEqual((full["hot_days_30d"],full["observed_days_30d"],full["recurrence_fraction"]),
                         (len(hist),len(days),len(hist)/len(days)))
        self.assertEqual(rare["recurrence_fraction"],1/len(days))
        self.assertIsNone(rare["anomaly_score"])
        self.assertEqual(full["anomaly_score"],0)
        unknown = features([*hist,target],target)
        self.assertIsNone(unknown["observed_days_30d"])
        self.assertIsNone(unknown["recurrence_fraction"])

    def test_stationary_escape_has_reasons_and_ignores_future_or_other_platform_frp(self):
        hist = [obs(T-timedelta(days=i),frp=10+i%3) for i in range(1,20)]
        target = obs(lon=4.013,frp=80)
        prior = features([*hist,target],target)
        self.assertTrue({"OUTSIDE_THERMAL_ENVELOPE","FRP_SPIKE","ESCAPE_INTO_VEGETATION",
                         "MOVING_AWAY_FROM_SOURCE"} <= set(prior["anomaly_reasons"]))
        changed = [*hist,target,obs(T+timedelta(seconds=1),frp=9e4)]
        self.assertEqual(features(changed,target),prior)
        other = obs(lon=4.013,frp=80,sat="MODIS_AQUA")
        self.assertIsNone(features([*hist,other],other)["frp_baseline_mw"])

    def test_flat_mad_and_sensor_window_comparability(self):
        hist = [obs(T-timedelta(days=i)) for i in range(1,20)]
        target = obs(frp=100)
        f=features([target,*hist],target)
        self.assertIn("FRP_SPIKE_FLAT_BASELINE",f["anomaly_reasons"])
        self.assertIsNone(f["frp_robust_z"])
        previous = [obs(T-timedelta(hours=1),lon=4+d,sat="MODIS_AQUA") for d in (0,.001,.002)]
        self.assertIsNone(features([target,*previous],target)["new_cells"])

    def test_clustering_preserves_isolated_and_excludes_future(self):
        rows = [obs(lon=4+.001*i,rid=str(i)) for i in range(3)]
        rows += [obs(lon=5,rid="isolated"),obs(T+timedelta(seconds=1),rid="future"),
                 obs(T-timedelta(hours=3),rid="older")]
        a=snapshot_clusters(rows,T)
        self.assertEqual(snapshot_clusters(rows[::-1],T),a)
        groups={r["detection_id"]:r["cluster_id"] for r in a}
        self.assertIsNone(groups["isolated"])
        self.assertIsNone(groups["older"])
        self.assertNotIn("future",groups)
        self.assertEqual([groups[str(i)] for i in range(3)],["0"]*3)

    def test_agricultural_escape_and_unknown(self):
        r=dict(previous_land_cover="cropland",land_cover="tree",new_cells=2,centroid_shift_m=1000,
               current_point_count=3,previous_point_count=3,sensor="VIIRS",anomaly_score=None)
        self.assertEqual(review(r),"REASSESS_CROPLAND_ESCAPE")
        self.assertEqual(review(dict(r,land_cover=None)),"UNKNOWN")
        self.assertEqual(review(dict(r,track_m=1500)),"UNKNOWN")


class ContextTests(unittest.TestCase):
    def test_weather_distance_age_and_same_station_change(self):
        def reading(at,rh):
            return {"lat":36,"lon":4,"site":"a","valid_at":at,"humidity_pct":rh}
        p=StationSeries([reading(T-timedelta(days=1,hours=1),60),reading(T-timedelta(hours=1),50),
                         reading(T,20)],["humidity_pct"],"humidity",50000,3,3600)
        cur=p.sample(36,4,T)
        self.assertEqual(cur["humidity_pct"],50)
        self.assertEqual(cur["humidity_age_h"],1)
        self.assertEqual(humidity_change(p,36,4,T,cur),-10)
        self.assertIsNone(p.sample(38,4,T)["humidity_pct"])
        self.assertIsNone(p.sample(36,4,T+timedelta(days=3))["humidity_pct"])

    def test_event_release_calendar_and_expiry(self):
        items=[polygon(),polygon(available_at=None),polygon(available_at="2025-01-01T00:00Z"),
               polygon(valid_at="2025-01-01T00:00Z")]
        index=DatedGeometry(items)
        self.assertEqual(len(index.nearby(36,4,T,25000,7)),1)
        self.assertEqual(index.nearby(36,4,T,25000,7)[0][0],0)
        self.assertFalse(index.nearby(36,4,T+timedelta(days=8),25000,7))
        cal=RegionalCalendar([polygon(activity="reported burn period",valid_until="2024-08-02T00:00Z")])
        self.assertEqual(cal.season(36,4,T),"reported burn period")
        self.assertIsNone(cal.season(36,4,T+timedelta(days=3)))
        self.assertIsNone(cal.season(38,4,T))

    def test_unavailable_cover_and_unpublished_flares(self):
        with ExitStack() as stack:
            cover=WorldCover([],stack)
            self.assertTrue(all(v is None for v in cover.sample(36,4,T).values()))
        inv=FlareInventory([{"lat":36,"lon":4}])
        self.assertIsNone(inv.sample(36,4,T-timedelta(days=100))["flare_distance_m"])
        self.assertAlmostEqual(inv.sample(36,4,T)["flare_distance_m"],0.)

    def test_standard_weak_labels_and_archive_reconciliation(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"modis_2023_Algeria.csv"
            r=dict(latitude="36",longitude="4",acq_time="45",acq_date="2023-01-01",instrument="MODIS",
                   satellite="Aqua",version="61.03",frp="0",type="0",confidence="80",daynight="D",scan="1")
            with path.open("w",newline="") as f:
                w=csv.DictWriter(f,r); w.writeheader()
                w.writerows([r,r,dict(r,latitude="999"),dict(r,type="3"),dict(r,type="2",version="NRT")])
            rows,bad,counts=read_archive(Path(tmp))
            self.assertEqual(counts[path.name],dict(raw=5,duplicate=1,accepted=3,rejected=1))
            self.assertEqual([x["weak_label"] for x in rows],["presumed_vegetation",None,None])
            self.assertEqual(rows[0]["scan_m"],1000.)
            self.assertEqual(rows[0]["acquired_at"].minute,45)
            self.assertEqual(bad[0]["row"],3)

    def test_train_only_column_selection_and_no_identifier_leakage(self):
        with TemporaryDirectory() as tmp:
            f=dict.fromkeys(CATEGORIES+NUMERIC)
            a=dict(f,id="a",split="train",frp_mw=10,sensor="VIIRS")
            b=dict(a,id="b",frp_mw=20,sensor="MODIS")
            c=dict(b,id="c",split="test",sensor=None,industrial_distance_m=1)
            labs=[dict(id=r["id"],weak_target="static_land") for r in (a,b,c)]
            _,cols=export_model_splits(Path(tmp),[a,b,c],labs)
            self.assertEqual(cols,["sensor","frp_mw"])
            with (Path(tmp)/"weak_test.csv").open() as f:
                self.assertEqual(list(csv.reader(f)),[["target",*cols],["0","__MISSING__","20"]])
        self.assertEqual(split_for(obs(lat=36.0001)),"buffer")

    def test_offline_build_empty_providers_idempotence_and_eonet_receipt(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            fixture(root/"raw",events=[dict(E,categories=[{"id":"wildfires","title":"Fire"}])])
            run(root/"raw",root/"clean")
            raw=root/"external"
            raw.mkdir()
            self.assertEqual(eonet_features(root/"clean",raw),[])
            bundle=build(root/"clean",raw,root/"features")
            self.assertEqual(build(root/"clean",raw,root/"features"),bundle)
            r=pq.read_table(bundle/"organizer_features.parquet").to_pylist()[0]
            self.assertEqual(r["split"],"inference")
            self.assertIsNone(r["humidity_pct"])
            self.assertEqual(r["review_status"],"UNKNOWN")
            (raw/"eonet_availability.json").write_text(json.dumps({"e/0":{
                "source":"receipt","available_at":"2026-11-29T00:00Z"}}))
            events=DatedGeometry(eonet_features(root/"clean",raw))
            self.assertFalse(events.nearby(36,4,r["as_of"],25000,7))
            self.assertEqual(len(events.nearby(36,4,r["as_of"]+timedelta(days=1),25000,7)),1)
