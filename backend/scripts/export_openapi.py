r"""Write the backend OpenAPI document and an endpoint index (no server needed).

    cd backend && .venv\Scripts\python.exe scripts\export_openapi.py

Outputs: docs/api/openapi.json, docs/api/endpoints.md (both generated; do not edit by hand).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.main import app  # noqa: E402


def main() -> None:
    spec = app.openapi()
    out = ROOT / "docs/api"
    out.mkdir(parents=True, exist_ok=True)
    (out / "openapi.json").write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    lines = ["# OEW backend endpoints (generated from OpenAPI)", "",
             f"> {spec['info']['description']}", "",
             "| Method | Path | Tag | Summary |", "|---|---|---|---|"]
    for path in sorted(spec["paths"]):
        for method, op in sorted(spec["paths"][path].items()):
            lines.append(f"| {method.upper()} | `{path}` | {', '.join(op.get('tags', []))} | {op.get('summary', '')} |")
    lines += ["", "WebSocket (not part of OpenAPI): `/api/v1/missions/{mission_id}/telemetry/ws` — protocol in "
              "`docs/modules/m10_simulation.md`.", ""]
    (out / "endpoints.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {out / 'openapi.json'} ({len(spec['paths'])} paths) and {out / 'endpoints.md'}")


if __name__ == "__main__":
    main()
