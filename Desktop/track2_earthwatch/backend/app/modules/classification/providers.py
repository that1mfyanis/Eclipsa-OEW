"""Optional context providers. Report positive evidence with source/time or return null."""

from bisect import bisect_right
from collections import defaultdict
from datetime import datetime, timedelta
from functools import lru_cache
from math import ceil, cos, floor, radians
from typing import Protocol

import numpy as np
from scipy.spatial import cKDTree
from shapely import Point, STRtree, box, prepare
from shapely.geometry import shape
from shapely.affinity import scale
from tifffile import TiffFile

from ..ingestion.normalize import timestamp
from .behaviour import EARTH, arc, xyz


class GeoProvider(Protocol):
    def sample(self, lat: float, lon: float, at: datetime) -> dict: ...


class AgriculturalCalendarProvider(Protocol):
    def season(self, lat: float, lon: float, at: datetime) -> str | None: ...


class StationSeries:
    """Nearest in-range location with a sufficiently recent eligible observation."""

    def __init__(self, rows, fields, prefix, radius_m, max_age_h, delay_s=0):
        self.fields, self.prefix = fields, prefix
        self.radius_m, self.max_age, self.delay = radius_m, max_age_h*3600, delay_s
        groups = defaultdict(dict)
        for r in rows:
            groups[r["lat"], r["lon"], r["site"]].setdefault(r["valid_at"].timestamp(), r)
        self.series = []
        coords = []
        for (lat, lon, site), readings in sorted(groups.items()):
            times = sorted(readings)
            coords.append(xyz(lat, lon))
            self.series.append((times, readings, site))
        self.tree = cKDTree(coords) if coords else None

    def sample(self, lat, lon, at):
        p = self.prefix
        out = dict.fromkeys([*self.fields, f"{p}_site", f"{p}_distance_m", f"{p}_age_h"])
        if self.tree is None:
            return out
        pos, t = xyz(lat, lon), at.timestamp()
        candidates = self.tree.query_ball_point(pos, 2*EARTH*np.sin(self.radius_m/(2*EARTH)))
        for i in sorted(candidates, key=lambda i: (np.linalg.norm(self.tree.data[i]-pos), i)):
            times, readings, site = self.series[i]
            j = bisect_right(times, t-self.delay)-1
            if j >= 0 and t-times[j] <= self.max_age:
                out.update({f: readings[times[j]][f] for f in self.fields})
                out.update({f"{p}_site": site, f"{p}_age_h": (t-times[j])/3600,
                            f"{p}_distance_m": float(arc(np.linalg.norm(self.tree.data[i]-pos)))})
                break
        return out


class FlareInventory:
    def __init__(self, sites):
        self.tree = cKDTree([xyz(r["lat"], r["lon"]) for r in sites]) if sites else None
        self.release = timestamp("2024-06-21T00:00Z")

    def sample(self, lat, lon, at):
        distance = None
        if self.tree is not None and at >= self.release:
            distance = float(arc(self.tree.query(xyz(lat, lon))[0]))
        return {"flare_distance_m": distance}


def humidity_change(provider, lat, lon, at, current):
    if current["humidity_pct"] is None:
        return None
    past = provider.sample(lat, lon, at-timedelta(days=1))
    if past["humidity_site"] == current["humidity_site"] and past["humidity_pct"] is not None:
        return current["humidity_pct"]-past["humidity_pct"]
    return None


COVER = {10: "tree", 20: "shrub", 30: "grass", 40: "cropland", 50: "built_up",
         60: "bare", 70: "snow_ice", 80: "water", 90: "herbaceous_wetland",
         95: "mangrove", 100: "moss_lichen"}
VEGETATION = {"tree", "shrub", "grass", "herbaceous_wetland", "mangrove"}


class WorldCover:
    def __init__(self, paths, stack):
        self.tiles = {}
        for path in paths:
            tif = stack.enter_context(TiffFile(path))
            page, geo = tif.pages[0], tif.geotiff_metadata
            if geo["GeographicTypeGeoKey"] != 4326 or geo["GTRasterTypeGeoKey"] != 1:
                raise ValueError(f"Unexpected WorldCover georeference: {path}")
            west, north = geo["ModelTiepoint"][3:5]
            dx, dy = geo["ModelPixelScale"][:2]
            self.tiles[round(west), round(north)] = tif, page, dx, dy
        self.block = lru_cache(maxsize=128)(self._read_block)

    def _read_block(self, key, index):
        tif, p, _, _ = self.tiles[key]
        tif.filehandle.seek(p.dataoffsets[index])
        buf = tif.filehandle.read(p.databytecounts[index])
        return p.decode(buf, index)[0].reshape(p.tilelength, p.tilewidth)

    def cover(self, lat, lon, at):
        # Conservative release gate for the 2021 v200 map published in 2022.
        if at.year < 2023:
            return None
        key = (3*floor(lon/3), 3*ceil(lat/3))
        if key not in self.tiles:
            return None
        _, p, dx, dy = self.tiles[key]
        col, row = floor((lon-key[0])/dx), floor((key[1]-lat)/dy)
        if not (0 <= row < p.imagelength and 0 <= col < p.imagewidth):
            return None
        block = (row//p.tilelength)*ceil(p.imagewidth/p.tilewidth)+col//p.tilewidth
        return COVER.get(int(self.block(key, block)[row%p.tilelength, col%p.tilewidth]))

    def sample(self, lat, lon, at):
        # A nine-point stencil explicitly measures sampled fractions rather than polygon area.
        step = np.degrees(500/EARTH)
        cells = [self.cover(lat+dy*step, lon+dx*step/max(.0001, cos(radians(lat))), at)
                 for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
        return dict(land_cover=cells[4], tree_fraction_9=cells.count("tree")/9 if None not in cells else None,
                    crop_fraction_9=cells.count("cropland")/9 if None not in cells else None)


class DatedGeometry:
    """A geographic envelope index with local metric distances to points or actual boundaries."""

    def __init__(self, features):
        self.items = []
        geoms = []
        for f in features:
            p, g = f["properties"], shape(f["geometry"])
            issued, valid = timestamp(p.get("available_at")), timestamp(p.get("valid_at"))
            if issued is None or valid is None or not p.get("source") or g.is_empty or not g.is_valid:
                continue
            lat0 = g.centroid.y
            sy = EARTH*np.pi/180
            sx = sy*cos(radians(lat0))
            metric = scale(g, xfact=sx, yfact=sy, origin=(0, 0))
            prepare(metric)
            self.items.append((p, issued, valid, metric, sx, sy))
            geoms.append(g)
        self.tree = STRtree(geoms)

    def nearby(self, lat, lon, at, radius_m, max_age_days=None):
        dy = np.degrees(radius_m/EARTH)*1.02
        dx = dy/max(.01, cos(radians(lat)))
        hits = []
        for i in self.tree.query(box(lon-dx, lat-dy, lon+dx, lat+dy)):
            p, issued, valid, geom, sx, sy = self.items[i]
            age = (at-valid).total_seconds()/86400
            if issued > at or age < 0 or max_age_days is not None and age > max_age_days:
                continue
            distance = geom.distance(Point(lon*sx, lat*sy))
            if distance <= radius_m:
                hits.append((float(distance), p))
        return sorted(hits, key=lambda x: (x[0], x[1]["source"]))


class RegionalCalendar:
    def __init__(self, features):
        self.index = DatedGeometry(features)

    def season(self, lat, lon, at):
        seasons = {p["activity"] for _, p in self.index.nearby(lat, lon, at, 0)
                   if p.get("activity") and timestamp(p.get("valid_until"))
                   and at <= timestamp(p["valid_until"])}
        return seasons.pop() if len(seasons) == 1 else None
