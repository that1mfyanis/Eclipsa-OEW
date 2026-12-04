# OEW demo viewer (simulation only)

A small standalone page for seeing the backend work. It lives outside `backend/`.
- The backend package does not import it or serve it.
- `serve_demo.py` wraps the unchanged backend app: it serves the page at `/demo/` and the API at `/`, from the same origin, so no CORS setup is needed.
- The page uses only the public API and the telemetry WebSocket. It has no external libraries and makes no CDN calls.

## Run
From the repository root:

```
backend\.venv\Scripts\python.exe demo\serve_demo.py --port 8765
```

Open http://127.0.0.1:8765/demo/. The API docs stay at http://127.0.0.1:8765/docs.

## What to try
**Tab 1 · Plan & fly**
1. Choose an incident; the depot defaults to its anchor. Click **Plan coverage**.
   - The map shows the polygon, the planned lawnmower route (turns drawn as semicircles) and the planned coverage.
   - Untick **Assume depot available** to see the honest result: UNKNOWN / SIMULATED_UNDETERMINED (depot availability and battery unknown).
2. **Create mission**, then **Start live**. The drone moves over the WebSocket, the flown track and the covered area grow, and the telemetry panel updates.
   - Speed buttons send `set_speed`. Pause, Resume, Abort and Restart send the mission commands.
3. **Fetch Open-Meteo snapshot** (network; only coordinates and dates are sent), select it as the weather source, and plan again.
   - The result shows `open-meteo:` wind sources and FORECAST flags.

**Tab 2 · Scenario & replan**
1. **Create scenario**: two SYNTHETIC events make the depot available with a full battery. Then **Create & start mission**.
2. While the mission flies, **Inject event**, for example a wind change. The page shows:
   - the recalculated outputs;
   - the in-flight replanning options with the one selected;
   - the successor mission, which continues the flight from the current position and keeps the coverage already flown.
3. Below that:
   - **Diff previous → current** shows the before/after inputs and outputs;
   - **Verify replay** recomputes every revision from the baseline;
   - **Save to file** writes `data/scenarios/<id>.json`.
4. Restart the server, type the id, and click **Load file**. The scenario is rebuilt and every revision hash is checked. A second load is refused (`SCENARIO_EXISTS`).

**Tab 3 · Real terrain**
1. **Load bundled DEM (Kabylie)** loads the bundled real elevation grid (Copernicus GLO-90; no network) and draws it.
2. Pick an example (EX-T1..T7, EX-G1). **Plan with these settings** shows:
   - the detours around the keep-out (hatched);
   - the altitude profile against the SYNTHETIC ceiling;
   - the expected result next to the actual one.
3. **Create & start mission** runs the mission with ground and AMSL altitude in the telemetry.

**Tab 4 · Drone ops**

The target is the tab-1 incident, depot, depot-state assumption and weather source. If a tab-3 example is selected, its geometry and terrain settings are used instead. See `docs/modules/drone_ops.md`.
1. **Create & start mission**, let it fly, then click **Return to base**. The page shows:
   - the FINAL check of the return (battery now and at the depot, legs, coverage kept);
   - the successor mission flying home live, while the parent mission is ABORTED.

   If the check fails, nothing changes.
2. **Search launch windows** checks each launch time over the horizon and shows a coloured strip, the first and best GO, and why the others failed. On the baseline grid, launches after 02:00Z are UNKNOWN (no later weather value).
3. **Plan sorties** chains flights over the area not yet covered. Each sortie is drawn in its own colour, with its number. Try INC-SYN-004 (FULL_COVERAGE in 3 sorties) or INC-SYN-007 (sectors).

Everything shown is offline simulation. It is never flight authorization.
