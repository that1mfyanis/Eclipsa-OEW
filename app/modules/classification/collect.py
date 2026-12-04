"""Download the fixed, public Algeria research inputs. Reuse an existing snapshot offline."""

import argparse
import csv
import hashlib
import json
import ssl
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from zipfile import ZipFile

import certifi

ROOT = Path(__file__).resolve().parents[4]
RAW = ROOT / "data/external/thermal"
WB = "https://thedocs.worldbank.org/en/doc/d01b4aebd8a10513c0e341de5e1f652e-0400072024/related/"
SOURCES = {
    f"{sensor}_{year}_Algeria.csv":
        f"https://firms.modaps.eosdis.nasa.gov/data/country/{sensor}/{year}/{sensor}_{year}_Algeria.csv"
    for sensor in ("modis", "viirs-snpp") for year in (2023, 2024)
}
SOURCES["flare_sites_2023.xlsx"] = WB + "2023-flare-volume-estimates-by-individual-flare.xlsx"
SOURCES["EMSR533.html"] = "https://mapping.emergency.copernicus.eu/activations/EMSR533/"
for area in ("AOI01", "AOI02"):
    name = f"EMSR533_{area}_DEL_MONIT04_r1_RTP01_v1_vector.zip"
    SOURCES[name] = f"https://cems-mapping-website.s3.eu-west-1.amazonaws.com/static/activations/EMSR533/{name}"
for tile in ("N36E003", "N36E006", "N30E006"):
    name = f"ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"
    SOURCES[name] = f"https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/{name}"
for start, stop in [("2023-01-01", "2024-01-01"), ("2024-01-01", "2025-01-01"),
                    ("2026-11-26", "2026-12-02")]:
    SOURCES[f"metar_{start}.csv"] = (
        "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?"
        "station=DAAG&station=DAAE&station=DABB&station=DAUH&station=DAOI&station=DAAV"
        f"&data=relh&year1={start[:4]}&month1={start[5:7]}&day1={start[8:]}"
        f"&year2={stop[:4]}&month2={stop[5:7]}&day2={stop[8:]}&tz=Etc%2FUTC"
        "&format=onlycomma&latlon=yes&missing=M&trace=T&report_type=3")


def validate(path, name):
    if name.endswith(".tif"):
        from tifffile import TiffFile
        with TiffFile(path) as src:
            if not src.pages[0].is_tiled or not src.geotiff_metadata:
                raise ValueError("Unexpected WorldCover raster")
    elif name == "EMSR533.html":
        if "Algeria Forest Fires" not in path.read_text("utf8"):
            raise ValueError("Unexpected Copernicus activation")
    elif name.endswith(".zip"):
        with ZipFile(path) as z:
            if not z.namelist():
                raise ValueError("Empty CEMS vector package")
    elif name.endswith(".xlsx"):
        with ZipFile(path) as z:
            if "xl/workbook.xml" not in z.namelist():
                raise ValueError("Expected Excel workbook")
    else:
        fields = {"station", "valid", "relh", "lat", "lon"} if name.startswith("metar") else {
            "latitude", "longitude", "frp", "acq_time", "acq_date", "type"}
        with path.open(encoding="utf-8-sig", newline="") as f:
            if not fields.issubset(next(csv.reader(f), [])):
                raise ValueError("Unexpected CSV header")


def collect(folder):
    folder.mkdir(parents=True, exist_ok=True)
    errors = {}
    for name, url in SOURCES.items():
        path = folder / name
        tmp = None
        try:
            if not path.exists():
                with NamedTemporaryFile(dir=folder, delete=False) as f:
                    tmp = Path(f.name)
                    req = Request(url, headers={"User-Agent": "OEW-research/1"})
                    ctx = ssl.create_default_context()
                    ctx.load_verify_locations(certifi.where())
                    for attempt in range(3):
                        try:
                            response = urlopen(req, timeout=120, context=ctx)
                            break
                        except HTTPError as exc:
                            if exc.code != 429 or attempt == 2:
                                raise
                            time.sleep(20 * (attempt + 1))
                    with response as resp:
                        while chunk := resp.read(1024 * 1024):
                            f.write(chunk)
                validate(tmp, name)
                tmp.replace(path)
            validate(path, name)
            print(name, path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)
        except (OSError, ValueError) as exc:
            errors[name] = str(exc)
            print(name, str(exc), flush=True)
        finally:
            if tmp:
                tmp.unlink(missing_ok=True)
    if errors:
        raise SystemExit(json.dumps(errors))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=RAW)
    collect(parser.parse_args().output)
