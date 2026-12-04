"""Road routing providers for M22. Routes follow road segments only: there is no straight-line fallback,
and a failed request returns no route (``NO_ROUTE`` / ``FAILED`` / ``UNAVAILABLE``), never a made-up one.

* ``LocalGraphRouter`` (default): Dijkstra on the loaded road network, weighted by travel time when every
  usable segment has a speed from the data, otherwise by distance (durations then stay unknown where a
  speed is missing). Alternatives: the shortest route on the full network, Yen's k shortest loopless routes
  on the network without currently blocked segments, and the shortest route that also avoids
  forecast-exposed segments, deduplicated. One-way segments are respected; segments with access
  restrictions are not used.
* ``OsrmRouter`` (optional): a configured OSRM HTTP server (``alternatives``, per-piece ``annotations``).
  It knows nothing about the fire or closures: M22 validates what it returns. Not verified against a live
  server in this repository; tests mock it.

No live traffic is modeled; durations are estimates from the data source.
"""

from __future__ import annotations

import heapq
import json
import math
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from app.core.geo import GEOD

from .roads import RoadNetwork

MAX_SPUR_SEARCHES = 200      # bound on Yen spur searches per request (keeps large networks responsive)
Edge = tuple[str, bool]      # (segment_id, forward = travelled from_node -> to_node)


@dataclass
class RouteCandidate:
    segment_ids: list[str]
    segment_coords: list[list[list[float]]]        # per segment, oriented in travel direction, [lon, lat]
    segment_lengths_m: list[float]
    segment_durations_s: list[Optional[float]]
    distance_m: float
    duration_s: Optional[float]
    alternative_sources: list[str]
    provider: str
    in_network: bool = True                        # segment ids refer to the local road network

    def key(self) -> tuple:
        return tuple(self.segment_ids)

    def geometry(self, fallback: Optional[tuple[float, float]] = None) -> dict[str, Any]:
        coords: list[list[float]] = []
        for seg in self.segment_coords:
            for c in seg:
                if not coords or coords[-1] != c:
                    coords.append(c)
        if len(coords) >= 2:
            return {"type": "LineString", "coordinates": coords}
        return {"type": "Point", "coordinates": list(fallback) if fallback else coords[0]}


@dataclass
class RoutingResult:
    provider: str
    provider_status: str                         # OK | NO_ROUTE | FAILED | UNAVAILABLE
    routes: list[RouteCandidate] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    data_revision: Optional[str] = None
    weight: Optional[str] = None


class LocalGraphRouter:
    name = "LOCAL_GRAPH"

    def __init__(self, network: RoadNetwork):
        self.network = network
        self.adj: dict[str, list[tuple[str, str, bool, Optional[float], float]]] = {}
        usable = [s for s in network.segments.values() if not s.restrictions]
        self.weight = "travel_time" if usable and all(s.speed_kmh for s in usable) else "distance"
        for s in sorted(usable, key=lambda s: s.segment_id):
            dur = s.length_m / (s.speed_kmh / 3.6) if s.speed_kmh else None
            w = dur if self.weight == "travel_time" else s.length_m
            self.adj.setdefault(s.from_node, []).append((s.to_node, s.segment_id, True, dur, w))
            if not s.oneway:
                self.adj.setdefault(s.to_node, []).append((s.from_node, s.segment_id, False, dur, w))

    # ------------------------------------------------------------------ search
    def _dijkstra(self, src: str, dst: str, banned_segments: set[str], banned_edges: frozenset = frozenset(),
                  banned_nodes: frozenset = frozenset()) -> Optional[tuple[float, list[str], list[Edge]]]:
        dist = {src: 0.0}
        prev: dict[str, tuple[str, Edge]] = {}
        heap = [(0.0, src)]
        done = set()
        while heap:
            c, u = heapq.heappop(heap)
            if u in done:
                continue
            done.add(u)
            if u == dst:
                break
            for v, sid, fwd, _, w in self.adj.get(u, ()):
                if sid in banned_segments or (sid, fwd) in banned_edges or v in banned_nodes or v in done:
                    continue
                nc = c + w
                if nc < dist.get(v, math.inf) - 1e-9:
                    dist[v] = nc
                    prev[v] = (u, (sid, fwd))
                    heapq.heappush(heap, (nc, v))
        if dst not in done:
            return None
        nodes, edges = [dst], []
        while nodes[-1] != src:
            u, e = prev[nodes[-1]]
            edges.append(e)
            nodes.append(u)
        return dist[dst], nodes[::-1], edges[::-1]

    def _edge_weight(self, e: Edge) -> float:
        s = self.network.segments[e[0]]
        return (s.length_m / (s.speed_kmh / 3.6)) if self.weight == "travel_time" else s.length_m

    def _yen(self, src: str, dst: str, k: int, banned: set[str]) -> tuple[list[tuple[float, list[str], list[Edge]]], bool]:
        first = self._dijkstra(src, dst, banned)
        if first is None:
            return [], False
        found = [first]
        pool: list[tuple[float, tuple, list[str], list[Edge]]] = []
        pooled = set()
        searches, truncated = 0, False
        while len(found) < k:
            _, nodes, edges = found[-1]
            for i in range(len(nodes) - 1):
                if searches >= MAX_SPUR_SEARCHES:
                    truncated = True
                    break
                root_edges = edges[:i]
                banned_e = frozenset(p[2][i] for p in found if p[2][:i] == root_edges and len(p[2]) > i)
                spur = self._dijkstra(nodes[i], dst, banned, banned_e, frozenset(nodes[:i]))
                searches += 1
                if spur is None:
                    continue
                total_edges = root_edges + spur[2]
                key = tuple(total_edges)
                if key in pooled or any(tuple(p[2]) == key for p in found):
                    continue
                cost = sum(self._edge_weight(e) for e in root_edges) + spur[0]
                pooled.add(key)
                heapq.heappush(pool, (cost, tuple(e[0] for e in total_edges), nodes[:i] + spur[1], total_edges))
            if not pool or truncated:
                break
            cost, _, n, e = heapq.heappop(pool)
            found.append((cost, n, e))
        return found, truncated

    def _candidate(self, edges: list[Edge], source: str) -> RouteCandidate:
        ids, coords, lengths, durs = [], [], [], []
        for sid, fwd in edges:
            s = self.network.segments[sid]
            c = s.geometry["coordinates"]
            ids.append(sid)
            coords.append([list(p) for p in (c if fwd else c[::-1])])
            lengths.append(s.length_m)
            durs.append(s.length_m / (s.speed_kmh / 3.6) if s.speed_kmh else None)
        total = sum(durs) if all(d is not None for d in durs) else None
        return RouteCandidate(segment_ids=ids, segment_coords=coords, segment_lengths_m=lengths,
                              segment_durations_s=durs, distance_m=round(sum(lengths), 1),
                              duration_s=round(total, 1) if total is not None else None,
                              alternative_sources=[source], provider=self.name)

    def route(self, origin_node: str, dest_node: str, *, k: int, blocked: set[str],
              forecast_exposed: set[str]) -> RoutingResult:
        if origin_node not in self.network.nodes or dest_node not in self.network.nodes:
            return RoutingResult(self.name, "NO_ROUTE", reasons=["ENDPOINT_NOT_ON_NETWORK"],
                                 data_revision=self.network.revision, weight=self.weight)
        if origin_node == dest_node:
            c = RouteCandidate([], [], [], [], 0.0, 0.0, ["ORIGIN_EQUALS_DESTINATION"], self.name)
            return RoutingResult(self.name, "OK", [c], ["ORIGIN_EQUALS_DESTINATION"], self.network.revision, self.weight)
        by_key: dict[tuple, RouteCandidate] = {}
        reasons: list[str] = []

        def add(edges: list[Edge], source: str):
            c = self._candidate(edges, source)
            if c.key() in by_key:
                by_key[c.key()].alternative_sources.append(source)
            else:
                by_key[c.key()] = c

        full = self._dijkstra(origin_node, dest_node, set())
        if full is not None:
            add(full[2], "SHORTEST_ON_FULL_NETWORK")
        paths, truncated = self._yen(origin_node, dest_node, k, set(blocked))
        for i, (_, _, edges) in enumerate(paths):
            add(edges, f"K_SHORTEST_AVOIDING_BLOCKED:{i + 1}")
        if truncated:
            reasons.append(f"ALTERNATIVE_SEARCH_TRUNCATED_AFTER_{MAX_SPUR_SEARCHES}_SPUR_SEARCHES")
        if not paths:
            reasons.append("NO_ROUTE_AVOIDING_CURRENTLY_BLOCKED_SEGMENTS")
        avoid = self._dijkstra(origin_node, dest_node, set(blocked) | set(forecast_exposed))
        if avoid is not None:
            add(avoid[2], "SHORTEST_AVOIDING_FORECAST_EXPOSED")
        else:
            reasons.append("NO_ROUTE_AVOIDING_FORECAST_EXPOSED_SEGMENTS")
        if self.weight == "distance":
            reasons.append("ROUTED_BY_DISTANCE_SPEED_MISSING_ON_SOME_SEGMENTS")
        routes = sorted(by_key.values(), key=lambda c: (c.duration_s if c.duration_s is not None else math.inf,
                                                        c.distance_m, c.segment_ids))
        return RoutingResult(self.name, "OK" if routes else "NO_ROUTE", routes, reasons, self.network.revision,
                             self.weight)


def _fetch_json(url: str, timeout_s: float) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "oew-m22-routing/0.1", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:     # noqa: S310 (configured server URL)
        return json.loads(resp.read().decode("utf-8"))


class OsrmRouter:
    name = "OSRM"

    def __init__(self, base_url: str, *, profile: str = "driving", timeout_s: float = 10.0,
                 fetch: Optional[Callable[[str, float], Any]] = None):
        if not base_url.startswith(("http://", "https://")):
            raise ValueError("OSRM base URL must be http(s)")
        self.base_url, self.profile, self.timeout_s = base_url.rstrip("/"), profile, timeout_s
        self.fetch = fetch or _fetch_json

    def route(self, o: tuple[float, float], d: tuple[float, float], *, k: int) -> RoutingResult:
        url = (f"{self.base_url}/route/v1/{self.profile}/{o[0]:.6f},{o[1]:.6f};{d[0]:.6f},{d[1]:.6f}"
               f"?alternatives={'true' if k > 1 else 'false'}&overview=full&geometries=geojson&steps=false"
               "&annotations=distance,duration,nodes")
        try:
            data = self.fetch(url, self.timeout_s)
        except Exception as exc:          # timeout, connection error, bad JSON: no route is invented
            return RoutingResult(self.name, "FAILED", reasons=[f"OSRM_REQUEST_FAILED:{type(exc).__name__}"])
        code = (data or {}).get("code") if isinstance(data, dict) else None
        if code in ("NoRoute", "NoSegment"):
            return RoutingResult(self.name, "NO_ROUTE", reasons=[f"OSRM_{code}"])
        if code != "Ok":
            return RoutingResult(self.name, "FAILED", reasons=[f"OSRM_CODE:{code}"])
        routes, reasons = [], []
        for ri, r in enumerate((data.get("routes") or [])[:k]):
            try:
                coords = [[float(c[0]), float(c[1])] for c in r["geometry"]["coordinates"]]
                dist_a, dur_a, nodes = [], [], []
                for leg in r.get("legs") or []:
                    ann = leg.get("annotation") or {}
                    dist_a += list(ann.get("distance") or [])
                    dur_a += list(ann.get("duration") or [])
                    nodes += list(ann.get("nodes") or [])[(1 if nodes else 0):]
            except (KeyError, TypeError, ValueError):
                reasons.append(f"OSRM_ROUTE_{ri}_MALFORMED")
                continue
            n = len(coords) - 1
            if n < 1:
                reasons.append(f"OSRM_ROUTE_{ri}_EMPTY")
                continue
            per_piece = len(dist_a) == n and len(dur_a) == n
            if not per_piece:
                reasons.append(f"OSRM_ROUTE_{ri}_NO_PER_SEGMENT_ANNOTATION_TOTAL_ONLY")
            ids = [(f"osm-node:{nodes[i]}-{nodes[i + 1]}" if len(nodes) == n + 1 else f"osrm:{ri}:{i}") for i in range(n)]
            lengths = ([float(x) for x in dist_a] if per_piece else
                       [abs(float(GEOD.line_length([coords[i][0], coords[i + 1][0]], [coords[i][1], coords[i + 1][1]])))
                        for i in range(n)])
            routes.append(RouteCandidate(
                segment_ids=ids, segment_coords=[[coords[i], coords[i + 1]] for i in range(n)],
                segment_lengths_m=lengths, segment_durations_s=[float(x) for x in dur_a] if per_piece else [None] * n,
                distance_m=round(float(r.get("distance", sum(lengths))), 1),
                duration_s=round(float(r["duration"]), 1) if r.get("duration") is not None else None,
                alternative_sources=[f"OSRM_ALTERNATIVE:{ri + 1}"], provider=self.name, in_network=False))
        if not routes:
            return RoutingResult(self.name, "NO_ROUTE", reasons=reasons + ["OSRM_RETURNED_NO_USABLE_ROUTE"])
        return RoutingResult(self.name, "OK", routes, reasons, data_revision=data.get("data_version"))


def degrade(result: RoutingResult, reason: str) -> RoutingResult:
    """A degraded provider: per-segment durations are dropped, only totals remain."""
    for c in result.routes:
        c.segment_durations_s = [None] * len(c.segment_ids)
    result.reasons.append(reason)
    return result
