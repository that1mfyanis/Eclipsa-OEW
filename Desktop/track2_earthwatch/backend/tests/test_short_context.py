import unittest
import pandas as pd
import numpy as np
from backend.app.modules.classification.short_context import reconstruct, SHORT_FEATURES

START = pd.Timestamp("2023-01-01T00:00:00Z")

def row(rid, hours, lon=4, dataset="organizer", scenario_id="baseline", revision=0):
    return dict(id=rid, lat=36, lon=lon, as_of=START+pd.Timedelta(hours=hours),
                dataset=dataset, scenario_id=scenario_id, revision=revision)

def compute(rows):
    return reconstruct(pd.DataFrame(rows)).set_index("id")

class ShortContextTests(unittest.TestCase):
    def test_first_and_incomplete_history(self):
        f = compute([row("a",0),row("b",12),row("c",30),row("d",60)])
        self.assertTrue(pd.isna(f.loc["a","sc_last_detection_h"]))
        self.assertTrue(pd.isna(f.loc["b","sc_active_0_24h"]))
        self.assertEqual(f.loc["c","sc_last_detection_h"],18)
        self.assertEqual(f.loc["d","sc_active_24_48h"],1)
        self.assertEqual(f.loc["d","sc_active_bins_72h"],1)
        self.assertEqual(f.loc["d","sc_persistence_fraction"],.5)
    def test_future_same_time_and_far_excluded(self):
        rows = [row("a",0,lon=5),row("b",24),row("same",24),row("future",25)]
        f=compute(rows)
        self.assertTrue(pd.isna(f.loc["b","sc_last_detection_h"]))
        self.assertEqual(f.loc["b","sc_active_0_24h"],0)
        pd.testing.assert_series_equal(f.loc["b"],compute(rows[:-1]).loc["b"])
    def test_archive_episode_reset(self):
        t=START.floor("96h")
        rows=[dict(row("a",0,dataset="archive"),as_of=t+pd.Timedelta(hours=95)),
              dict(row("b",0,dataset="archive"),as_of=t+pd.Timedelta(hours=96))]
        f=compute(rows)
        self.assertEqual(f.loc["b","sc_age_h"],0)
        self.assertTrue(pd.isna(f.loc["b","sc_last_detection_h"]))
    def test_stream_isolation(self):
        f=compute([row("a",0,dataset="archive"),row("b",0),
                   row("c",1,scenario_id="other"),row("d",2,revision=1)])
        self.assertTrue(f["sc_last_detection_h"].isna().all())
    def test_window_edges_and_cap(self):
        f=compute([row("a",0),row("b",24),row("c",48),row("d",72),row("e",100)])
        self.assertEqual(f.loc["d","sc_active_bins_72h"],3)
        self.assertEqual(f.loc["d","sc_persistence_fraction"],1)
        self.assertEqual(f.loc["e","sc_age_h"],72)
    def test_labels_do_not_affect_features_and_order(self):
        rows=pd.DataFrame([row("b",12),row("a",0)])
        x=reconstruct(rows.assign(label="a"))
        y=reconstruct(rows.assign(label="b"))
        pd.testing.assert_frame_equal(x,y)
        self.assertEqual(list(x.id),["b","a"])
        self.assertEqual(x.shape,(2,9))
    def test_invalid_context(self):
        for rows in ([row("a",0),row("a",1)], [row("a",0,lon=181)],
                     [dict(row("a",0),as_of="2023-01-01 00:00:00")]):
            with self.assertRaises(ValueError):
                compute(rows)
    def test_antimeridian(self):
        f=compute([row("a",0,lon=179.999),row("b",1,lon=-179.999)])
        self.assertEqual(f.loc["b","sc_last_detection_h"],1)

if __name__=="__main__":
    unittest.main()
