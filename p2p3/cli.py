from __future__ import annotations

import argparse
import json
import logging
import threading

from .api import create_app
from .config import Settings
from .datasets import DatasetImporter
from .incident_import import (
    CLUSTERED_DETECTIONS_PATH,
    FOOTPRINTS_PATH,
    WEATHER_PATH,
    import_incident_footprints,
)
from .service import P2P3Service


def _import_incidents_in_background(settings: Settings) -> None:
    """P1 footprints -> P3 incidents, P2 spread and threats, P3 alerts; idempotent, so only the first start does work."""
    log = logging.getLogger("p2p3")
    try:
        result = import_incident_footprints(P2P3Service(settings))
    except (FileNotFoundError, OSError, ValueError) as exc:
        log.warning("P1 incident footprints were not imported: %s", exc)
        return
    log.info("P1 incident footprints: %d imported, %d already in P3, %d not fire candidates, %d errors",
             len(result["imported"]), len(result["skipped_existing"]), len(result["skipped_not_fire"]),
             len(result["errors"]))


def main() -> None:
    parser = argparse.ArgumentParser(description="Eclipsa primitive P2/P3 module")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db", help="Initialize or verify the SQLite schema")
    validate = sub.add_parser("validate-data", help="Validate all supplied datasets")
    validate.add_argument("--source-dir", default="data/raw")
    validate.add_argument("--persist-rejections", action="store_true")
    import_data = sub.add_parser("import-data", help="Validate datasets and import in-scope protected geofences")
    import_data.add_argument("--source-dir", default="data/raw")
    import_incidents = sub.add_parser(
        "import-incidents",
        help="Register P1 fire footprints as P3 incidents, run P2 spread and threats, then P3 alerts",
    )
    import_incidents.add_argument("--footprints", default=str(FOOTPRINTS_PATH))
    import_incidents.add_argument("--weather", default=str(WEATHER_PATH))
    import_incidents.add_argument("--detections", default=str(CLUSTERED_DETECTIONS_PATH))
    serve = sub.add_parser("serve", help="Run the REST API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    settings = Settings.from_env()
    logging.basicConfig(level=settings.log_level)
    service = P2P3Service(settings)
    if args.command == "init-db":
        print(json.dumps(service.database.health(), indent=2))
    elif args.command == "validate-data":
        result = DatasetImporter(service.database, args.source_dir).validate_all(persist_rejections=args.persist_rejections)
        print(json.dumps(result, indent=2, default=str))
    elif args.command == "import-data":
        importer = DatasetImporter(service.database, args.source_dir)
        print(json.dumps({"validation": importer.validate_all(persist_rejections=True), "geofences": importer.import_geofences()}, indent=2, default=str))
    elif args.command == "import-incidents":
        result = import_incident_footprints(service, args.footprints, args.weather, args.detections)
        print(json.dumps(result, indent=2, default=str))
    elif args.command == "serve":
        import uvicorn
        try:
            seeded = DatasetImporter(service.database, "data/raw").import_geofences()
            if seeded["imported"]:
                logging.getLogger("p2p3").info("Imported %d organizer protected zones", seeded["imported"])
        except (FileNotFoundError, ValueError) as exc:
            logging.getLogger("p2p3").warning("Organizer geofences were not auto-imported: %s", exc)
        # The spread runs take about a minute in all; the API starts serving meanwhile.
        threading.Thread(target=_import_incidents_in_background, args=(settings,),
                         name="p2p3-incident-import", daemon=True).start()
        uvicorn.run(create_app(settings), host=args.host, port=args.port)


if __name__ == "__main__":
    main()

