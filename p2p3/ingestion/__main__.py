import argparse
import csv
import json
from pathlib import Path

from .contracts import DEFAULT_BBOX
from .export import run


def main():
    root = Path(__file__).resolve().parents[2]
    cli = argparse.ArgumentParser(description="Build the M0 organizer dataset snapshot")
    cli.add_argument("--input", type=Path, default=root / "data/raw")
    cli.add_argument("--output", type=Path, default=root / "data/clean")
    cli.add_argument("--aoi-bbox", type=float, nargs=4, default=DEFAULT_BBOX,
                     metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    cli.add_argument("--wind-convention", choices=("from", "to"), default="from")
    args = cli.parse_args()
    try:
        manifest = run(args.input, args.output, args.aoi_bbox, args.wind_convention)
    except (ValueError, OSError, csv.Error) as exc:
        cli.exit(1, f"M0: {exc}\n")
    print(json.dumps(manifest["counts"], indent=2))
    print(f"Published {args.output.resolve()}")


if __name__ == "__main__":
    main()
