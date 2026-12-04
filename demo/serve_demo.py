"""Demo viewer launcher (outside the backend): serves demo/static at /demo and the
unchanged OEW backend at /. Same origin, so the page calls the API and the
telemetry WebSocket directly. The backend package does not import this file.

Run from the repository root:

    backend\\.venv\\Scripts\\python.exe demo\\serve_demo.py [--port 8765]

then open http://127.0.0.1:8765/demo/  (API docs stay at /docs).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))

import uvicorn  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.responses import RedirectResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from app.main import app as api  # noqa: E402

root = FastAPI(title="OEW demo viewer (simulation only)", docs_url=None, redoc_url=None, openapi_url=None)


@root.get("/", include_in_schema=False)
def index():
    return RedirectResponse("/demo/")


root.mount("/demo", StaticFiles(directory=HERE / "static", html=True), name="demo")
root.mount("/", api)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    uvicorn.run(root, host=a.host, port=a.port, log_level="info")


if __name__ == "__main__":
    main()
