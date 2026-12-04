from __future__ import annotations

import math
from pathlib import Path
from typing import Protocol


WORLDCOVER_CLASSES: dict[int, str] = {
    10: "FOREST",
    20: "SHRUBLAND",
    30: "GRASSLAND",
    40: "CROPLAND",
    50: "BUILT_UP",
    60: "BARE_LAND",
    70: "BARE_LAND",  # snow/ice is non-vegetated
    80: "WATER",
    90: "GRASSLAND",  # herbaceous wetland
    95: "FOREST",     # mangroves
    100: "GRASSLAND", # moss/lichen
}


class FuelProvider(Protocol):
    def classify(self, longitude: float, latitude: float) -> str: ...


class ConstantFuelProvider:
    def __init__(self, fuel: str = "UNKNOWN"):
        self.fuel = fuel.upper()

    def classify(self, longitude: float, latitude: float) -> str:
        return self.fuel


class WorldCoverProvider:
    """Optional ESA WorldCover 2021 v200 COG sampler.

    Rasterio is imported lazily so the base module stays lightweight. Failures return
    UNKNOWN rather than fabricating vegetation.
    """

    def __init__(self, cache_dir: str | Path | None = None):
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self._datasets: dict[str, object] = {}

    @staticmethod
    def tile_id(longitude: float, latitude: float) -> str:
        south = math.floor(latitude / 3) * 3
        west = math.floor(longitude / 3) * 3
        return f"{'N' if south >= 0 else 'S'}{abs(south):02d}{'E' if west >= 0 else 'W'}{abs(west):03d}"

    @classmethod
    def remote_url(cls, longitude: float, latitude: float) -> str:
        tile = cls.tile_id(longitude, latitude)
        filename = f"ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"
        return f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/{filename}"

    def classify(self, longitude: float, latitude: float) -> str:
        try:
            import rasterio
        except ImportError:
            return "UNKNOWN"
        tile = self.tile_id(longitude, latitude)
        source: str
        if self.cache_dir:
            local = self.cache_dir / f"ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"
            source = str(local) if local.exists() else self.remote_url(longitude, latitude)
        else:
            source = self.remote_url(longitude, latitude)
        try:
            dataset = self._datasets.get(source)
            if dataset is None:
                dataset = rasterio.open(source)
                self._datasets[source] = dataset
            code = int(next(dataset.sample([(longitude, latitude)]))[0])
            return WORLDCOVER_CLASSES.get(code, "UNKNOWN")
        except Exception:
            return "UNKNOWN"

