# OEW backend endpoints (generated from OpenAPI)

> Offline software simulation only. Not flight authorization, not a safety assessment, not a command to any aircraft.

| Method | Path | Tag | Summary |
|---|---|---|---|
| GET | `/api/v1/baseline` | M0 baseline (read-only) | Baseline Status |
| GET | `/api/v1/baseline/detections` | M0 baseline (read-only) | Baseline Detections |
| GET | `/api/v1/baseline/detections/{detection_id}` | M0 baseline (read-only) | Baseline Detection |
| GET | `/api/v1/baseline/events` | M0 baseline (read-only) | Baseline Events |
| GET | `/api/v1/baseline/quality` | M0 baseline (read-only) | Baseline Quality |
| GET | `/api/v1/baseline/quarantine/{collection}` | M0 baseline (read-only) | Baseline Quarantine |
| POST | `/api/v1/coverage/compare` | coverage (simulation only) | Compare |
| POST | `/api/v1/coverage/plan` | coverage (simulation only) | Plan |
| POST | `/api/v1/coverage/sorties` | drone operations (simulation only) | Multi Sortie |
| GET | `/api/v1/depots` | feasibility (simulation only) | List Depots |
| POST | `/api/v1/depots/{depot_id}/reachability` | feasibility (simulation only) | Depot Reachability |
| POST | `/api/v1/feasibility/launch-windows` | drone operations (simulation only) | Launch Window Search |
| POST | `/api/v1/feasibility/preliminary` | feasibility (simulation only) | Preliminary |
| POST | `/api/v1/feasibility/route` | feasibility (simulation only) | Route Feasibility |
| GET | `/api/v1/geofences` | terrain & obstacles (simulation only) | Geofences |
| GET | `/api/v1/health` | feasibility (simulation only) | Health |
| GET | `/api/v1/incidents` | feasibility (simulation only) | List Incidents |
| GET | `/api/v1/incidents/{incident_id}/medical-response/hospitals` | medical response (advisory simulation) | Incident Hospitals |
| GET | `/api/v1/medical-response/assessments` | medical response (advisory simulation) | List Assessments |
| POST | `/api/v1/medical-response/assessments` | medical response (advisory simulation) | Create Assessment |
| GET | `/api/v1/medical-response/assessments/{assessment_id}` | medical response (advisory simulation) | Get Assessment |
| POST | `/api/v1/medical-response/assessments/{assessment_id}/replan` | medical response (advisory simulation) | Replan Assessment |
| POST | `/api/v1/medical-response/assessments/{assessment_id}/replay` | medical response (advisory simulation) | Replay Assessment |
| GET | `/api/v1/medical-response/assessments/{assessment_id}/revisions` | medical response (advisory simulation) | Assessment Revisions |
| GET | `/api/v1/medical-response/assessments/{assessment_id}/road-exposure` | medical response (advisory simulation) | Assessment Road Exposure |
| GET | `/api/v1/medical-response/assessments/{assessment_id}/routes` | medical response (advisory simulation) | Assessment Routes |
| GET | `/api/v1/medical-response/datasets` | medical response (advisory simulation) | Datasets |
| GET | `/api/v1/medical-response/forecasts/{forecast_id}` | medical response (advisory simulation) | Get Forecast |
| GET | `/api/v1/missions` | missions (simulation only) | List Missions |
| POST | `/api/v1/missions` | missions (simulation only) | Create Mission |
| GET | `/api/v1/missions/{mission_id}` | missions (simulation only) | Get Mission |
| POST | `/api/v1/missions/{mission_id}/abort` | missions (simulation only) | Abort |
| GET | `/api/v1/missions/{mission_id}/coverage` | missions (simulation only) | Coverage |
| POST | `/api/v1/missions/{mission_id}/pause` | missions (simulation only) | Pause |
| POST | `/api/v1/missions/{mission_id}/replay` | missions (simulation only) | Replay |
| POST | `/api/v1/missions/{mission_id}/require-replan` | missions (simulation only) | Require Replan |
| POST | `/api/v1/missions/{mission_id}/restart` | missions (simulation only) | Restart |
| POST | `/api/v1/missions/{mission_id}/resume` | missions (simulation only) | Resume |
| POST | `/api/v1/missions/{mission_id}/return-to-base` | drone operations (simulation only) | Return To Base |
| POST | `/api/v1/missions/{mission_id}/run` | missions (simulation only) | Run To End |
| POST | `/api/v1/missions/{mission_id}/speed` | missions (simulation only) | Set Speed |
| POST | `/api/v1/missions/{mission_id}/start` | missions (simulation only) | Start |
| POST | `/api/v1/missions/{mission_id}/step` | missions (simulation only) | Step |
| GET | `/api/v1/missions/{mission_id}/telemetry` | missions (simulation only) | Telemetry |
| GET | `/api/v1/scenarios` | scenarios (simulation only) | List Scenarios |
| POST | `/api/v1/scenarios` | scenarios (simulation only) | Create |
| GET | `/api/v1/scenarios/compare` | scenarios (simulation only) | Compare |
| GET | `/api/v1/scenarios/dependency-graph` | scenarios (simulation only) | Dependency Graph |
| POST | `/api/v1/scenarios/import` | scenarios (simulation only) | Import Document |
| GET | `/api/v1/scenarios/saved` | scenarios (simulation only) | Saved Scenarios |
| POST | `/api/v1/scenarios/saved/{scenario_id}/load` | scenarios (simulation only) | Load Saved |
| GET | `/api/v1/scenarios/{scenario_id}` | scenarios (simulation only) | Get Scenario |
| GET | `/api/v1/scenarios/{scenario_id}/diff` | scenarios (simulation only) | Diff |
| POST | `/api/v1/scenarios/{scenario_id}/events` | scenarios (simulation only) | Inject |
| GET | `/api/v1/scenarios/{scenario_id}/export` | scenarios (simulation only) | Export |
| GET | `/api/v1/scenarios/{scenario_id}/hotspots` | scenarios (simulation only) | Hotspots |
| POST | `/api/v1/scenarios/{scenario_id}/missions` | scenarios (simulation only) | Create Mission |
| POST | `/api/v1/scenarios/{scenario_id}/replay` | scenarios (simulation only) | Replay |
| GET | `/api/v1/scenarios/{scenario_id}/revisions` | scenarios (simulation only) | Revisions |
| GET | `/api/v1/scenarios/{scenario_id}/revisions/{revision_id}` | scenarios (simulation only) | Revision |
| POST | `/api/v1/scenarios/{scenario_id}/save` | scenarios (simulation only) | Save |
| GET | `/api/v1/terrain/examples` | terrain & obstacles (simulation only) | Examples |
| GET | `/api/v1/terrain/snapshots` | terrain & obstacles (simulation only) | List Snapshots |
| POST | `/api/v1/terrain/snapshots` | terrain & obstacles (simulation only) | Create Snapshot |
| POST | `/api/v1/terrain/snapshots/bundled/{name}` | terrain & obstacles (simulation only) | Load Bundled |
| GET | `/api/v1/terrain/snapshots/{snapshot_id}` | terrain & obstacles (simulation only) | Get Snapshot |
| GET | `/api/v1/terrain/snapshots/{snapshot_id}/elevation` | terrain & obstacles (simulation only) | Elevation |
| GET | `/api/v1/terrain/snapshots/{snapshot_id}/keep-out` | terrain & obstacles (simulation only) | Keep Out |
| POST | `/api/v1/weather/open-meteo/snapshots` | weather | Create Snapshot |
| POST | `/api/v1/weather/sample` | weather | Sample |
| GET | `/api/v1/weather/snapshots` | weather | List Snapshots |
| GET | `/api/v1/weather/snapshots/{snapshot_id}` | weather | Get Snapshot |

WebSocket (not part of OpenAPI): `/api/v1/missions/{mission_id}/telemetry/ws` — protocol in `docs/modules/m10_simulation.md`.
