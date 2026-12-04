from __future__ import annotations

import argparse
import json
import logging

from .api import create_app
from .config import Settings
from .datasets import DatasetImporter
from .service import P2P3Service


def main() -> None:
    parser = argparse.ArgumentParser(description="Eclipsa primitive P2/P3 module")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db", help="Initialize or verify the SQLite schema")
    validate = sub.add_parser("validate-data", help="Validate all supplied datasets")
    validate.add_argument("--source-dir", default="Desktop/track2_earthwatch")
    validate.add_argument("--persist-rejections", action="store_true")
    import_data = sub.add_parser("import-data", help="Validate datasets and import in-scope protected geofences")
    import_data.add_argument("--source-dir", default="Desktop/track2_earthwatch")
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
    elif args.command == "serve":
        import uvicorn
        uvicorn.run(create_app(settings), host=args.host, port=args.port)


if __name__ == "__main__":
    main()

