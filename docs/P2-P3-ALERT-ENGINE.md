# P2/P3 Alert Engine

## State comparison

Every evaluation persists a snapshot and compares it with the preceding snapshot. The states are:

- `NEW`: the first assessment of a persisted incident.
- `ESCALATED`: configured FRP, footprint, spread, ETI, or dangerous-wind thresholds were crossed.
- `ZONE_THREATENED`: a zone ID appears in the current threat set but not the preceding set.
- `STABLE`: no meaningful transition; active conditions are evaluated for repeat suppression/renotification.

Adding another detection does not produce `NEW` once a prior snapshot exists.

## Defaults and configuration

| Parameter | Default |
|---|---:|
| FRP increase | 50% |
| Footprint increase | 35% |
| Spread-rate increase | 40% |
| Significant ETI reduction | 30 minutes |
| Dangerous wind | 40 km/h |
| Cooldown | 1,800 seconds |
| WARNING / HIGH / CRITICAL score | 25 / 50 / 75 |

PATCH `/api/v1/config` with `alerts`, `weights`, or `spread` sections. Unknown keys are rejected and accepted configurations are appended to the database history.

## Explainable score

The operational index is capped at 100 and exposes every factor:

| Factor | Maximum default contribution |
|---|---:|
| FRP increase | 20 |
| Footprint expansion | 15 |
| Spread-rate increase | 10 |
| ETI | 30 |
| Population exposure | 10 |
| Zone criticality | 10 |
| Dangerous weather | 5 |

Footprint expansion and spread rate are correlated, so only their larger contribution enters the total. Both remain visible for explanation. Missing population contributes zero rather than an invented estimate. This score is a configurable prioritization index, not a probability or scientifically calibrated risk forecast.

## Deduplication and escalation

Stable identity is:

```text
scenario_id | incident_id | alert_type | protected_zone_id-or-'-' | severity
```

The condition key omits severity and supports inhibition/escalation comparison. Scenario identity is also stored on snapshots and alerts: comparison, repetition suppression and severity inhibition never cross scenarios, and a non-baseline evaluation does not overwrite the incident's baseline operational state. A SQLite unique constraint on `dedup_key` plus `BEGIN IMMEDIATE` serializes local writers.

`GET /api/v1/alerts` defaults to the operational `baseline` scenario so synthetic evaluations do not appear in the normal alert feed. Pass a specific `scenario_id` to inspect that scenario; the service-level query accepts `None` when an explicit cross-scenario audit is required.

- An unchanged active condition inside cooldown creates a `suppressions` row and no notification attempt.
- A repetition after cooldown updates and renotifies the same alert.
- A meaningful change within cooldown records `ESCALATION_BYPASS` and notifies immediately.
- A higher severity creates a new stable alert record, resolves/inhibits the lower-priority active record, preserves its history, and bypasses cooldown.
- Each protected zone has a different condition/dedup key, so a new zone is never hidden by an incident-level or other-zone alert.
- Acknowledgement changes neither lifecycle nor future escalation behavior.
- Resolution preserves the alert and audit history. A new meaningful evaluation can reactivate the stable record; explicit reopening is also supported.

## Audit and metrics

`alert_events` is append-only for create, renotify, bypass, inhibition, acknowledgement, resolution, and reopening. `suppressions` records each discarded repetition and evaluation. `notification_attempts` distinguishes simulation from real delivery.

The metrics endpoint exposes total generated records, suppressed repetitions, escalation bypasses, acknowledgements, unresolved critical alerts, and average acknowledgement latency.

## Notification boundary

`NotificationAdapter` separates generation from delivery. The included adapter writes `SIMULATED` and logs locally. `AlertmanagerAdapter` is an explicit unconfigured boundary; future web/email/SMS/webhook/Alertmanager adapters can be added without changing scoring or deduplication.

