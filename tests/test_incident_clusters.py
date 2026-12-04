import unittest
from datetime import UTC, datetime, timedelta
from math import cos, degrees, radians

from backend.app.modules.classification.behaviour import EARTH
from backend.app.modules.classification.clustering import snapshot_clusters
from backend.app.modules.classification.incident_clusters import ClusterConfig, cluster_candidates


AT = datetime(2024, 8, 12, 13, tzinfo=UTC)


def point(rid, east=0, north=0, minutes=0, **metadata):
    return dict(id=rid, lat=36 + degrees(north / EARTH),
                lon=4 + degrees(east / (EARTH * cos(radians(36)))),
                acquired_at=AT + timedelta(minutes=minutes), **metadata)


def groups(rows, at=AT, config=ClusterConfig()):
    return {frozenset(r["id"] for r in item.detections) for item in cluster_candidates(rows, at, config)}


class ClusteringTests(unittest.TestCase):
    def test_nearby_concurrent_viirs_fires_are_split(self):
        rows = [point("a1"), point("a2", 45), point("a3", 80, 45)]
        rows += [point("b1", 1400), point("b2", 1445), point("b3", 1480, 45)]
        expected = {frozenset(("a1","a2","a3")), frozenset(("b1","b2","b3"))}
        self.assertEqual(groups(rows), expected)
        self.assertEqual(len({r["cluster_id"] for r in snapshot_clusters(rows, AT)}), 1)

    def test_spatial_only_vs_spatiotemporal_and_future_gates(self):
        rows = [point(f"{prefix}{i}", 40*i, minutes=minutes)
                for prefix, minutes in [("a", -120), ("b", 0)] for i in range(3)]
        rows += [point("future", minutes=1), point("outside", minutes=-361)]
        self.assertEqual(groups(rows), {frozenset(f"{p}{i}" for i in range(3)) for p in ("a","b")})
        self.assertEqual(groups(rows, config=ClusterConfig(algorithm="dbscan")),
                         {frozenset(f"{p}{i}" for p in ("a","b") for i in range(3))})

    def test_coarse_pixel_allowance_and_cap(self):
        rows = [point(str(i), i*1400, sensor="VIIRS") for i in range(3)]
        self.assertEqual(len(groups(rows)), 3)
        self.assertEqual(len(groups([dict(r, sensor="MODIS") for r in rows])), 1)
        separated = [point(str(i), i*2500, sensor="VIIRS", scan_m=9000.) for i in range(3)]
        self.assertEqual(len(groups(separated)), 3)

    def test_border_goes_to_nearest_core(self):
        rows = [point(f"a{i}", x) for i,x in enumerate([10,90,100,250])]
        rows += [point(f"b{i}", x) for i,x in enumerate([2300,2500,2510,2520])]
        rows += [point("bridge", 1300)]
        result = groups(rows, config=ClusterConfig(min_points=4))
        self.assertIn(frozenset(("bridge","b0","b1","b2","b3")), result)
        self.assertEqual(len(result), 2)

    def test_span_limits_a_detection_chain(self):
        rows = [point(f"{pass_index}:{i}", 30*i, minutes=minute)
                for pass_index, minute in enumerate([-300,-240,-180,-120,-60,0])
                for i in range(3)]
        free = cluster_candidates(rows, AT, ClusterConfig(max_span_h=None))
        bounded = cluster_candidates(rows, AT)
        self.assertEqual(len(free),1)
        self.assertGreater(len(bounded),1)
        self.assertEqual(sum(len(g.detections) for g in bounded),len(rows))
        for g in bounded:
            times = [r["acquired_at"] for r in g.detections]
            self.assertLessEqual(max(times)-min(times),timedelta(hours=3))

    def test_sparse_or_identical_centres_are_preserved(self):
        rows = [point(str(i)) for i in range(3)] + [point("far",100000)]
        result = cluster_candidates(rows, AT)
        self.assertEqual(len(result),4)
        self.assertTrue(all(g.status == "isolated" and not g.core_count for g in result))
        self.assertEqual(len({g.id for g in result}),4)

    def test_determinism_and_causal_id_anchor(self):
        rows = [point("c",100), point("a"), point("b",50)]
        first = cluster_candidates(rows,AT)
        self.assertEqual(first,cluster_candidates(rows[::-1],AT))
        added = point("later",150,minutes=10)
        self.assertEqual(first,cluster_candidates([*rows,added],AT))
        self.assertEqual(first[0].id,cluster_candidates([*rows,added],AT+timedelta(minutes=10))[0].id)

    def test_longitude_wrap_uses_geographic_distance(self):
        rows = [dict(point("a"), lon=179.998), dict(point("b"), lon=-179.998), dict(point("c"), lon=179.995)]
        self.assertEqual(groups(rows), {frozenset(("a", "b", "c"))})

    def test_invalid_candidate_inputs(self):
        with self.assertRaisesRegex(ValueError,"unique IDs"):
            cluster_candidates([point("duplicate"), point("duplicate", 10)],AT)
        with self.assertRaisesRegex(ValueError,"one dataset"):
            cluster_candidates([point("a", dataset="archive"), point("b", dataset="organizer")],AT)
        with self.assertRaisesRegex(ValueError,"timezone"):
            cluster_candidates([],AT.replace(tzinfo=None))
        with self.assertRaisesRegex(ValueError,"WGS84"):
            cluster_candidates([dict(point("a"),lat=float("nan"))],AT)
        self.assertEqual(cluster_candidates([], AT), [])
