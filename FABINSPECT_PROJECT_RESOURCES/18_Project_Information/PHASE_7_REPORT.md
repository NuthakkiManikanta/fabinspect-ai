# Phase 7 exploratory backend report

The FastAPI 1.0.0 local application, persistent SQLite schema, five-model inspection service, protected artifacts, analytics and exports are implemented. ResNet18 remains the default. The Enhanced PatchCore model is identified as a research candidate. No frontend or final university report was started.

## API and operating contract

Run `run_backend.bat` for [Swagger](http://127.0.0.1:8000/docs). See [README](../README.md) for the first-run administrator command and manual Uvicorn launch. No administrator password or production inspection rows were seeded. Test credentials and records existed only in isolated runs.

The operational listener returned HTTP 200 for health, readiness, Swagger and OpenAPI, with HTTP 401 for unauthenticated history. [Launch evidence](../results/evidence/phase7-launch.json)

- Public checks are `GET /health`, `GET /ready`, `GET /docs` and `GET /openapi.json`.
- Under `/api/v1`, auth routes include `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`. ADMIN can list and create users at `/users`.
- Model routes are `GET /models`, `GET /models/comparison` and `GET /models/{model_id}`.
- Inspection routes include `POST /inspections`, `POST /inspections/batch`, paginated `GET /inspections`, inspection details, batch list/details and protected localisation artifacts.
- Analytics includes `/analytics/summary`, `/analytics/decisions`, `/analytics/latency`, `/analytics/models`. Protected CSV exports are `/exports/inspections.csv` and `/exports/batches/{batch_id}.csv`. ADMIN can access `/system/status`.

See [OpenAPI](../results/evidence/phase7-openapi.json) for exact fields, authentication and error contracts. SQLite stores users, sessions, inspections, batches, system events and audit logs. Snapshot details include the checkpoint digest, UTC time, decision, threshold, explicitly optional probabilities and artifact references. [Engineering record, diagrams and threat model](PHASE_7_ENGINEERING.md)

## Real loopback HTTP inspections

Each model inspected the same normal validation JPEG and the same defective validation image encoded as PNG. All ten accepted uploads persisted. Misclassifications are preserved below. Anomaly models supplied heatmaps, overlays and raw maps. Mixed batch: one PASS and one HOLD. Unauthenticated artifact and history requests, insufficient roles and revoked sessions were verified.

| Model | Normal JPEG outcome and score | Defective PNG outcome and score | Threshold |
|---|---:|---:|---:|
| Custom CNN | PASS 0.01929 | PASS 0.01508 | 0.04941 |
| ResNet18 | PASS 0.06283 | REJECT 0.35273 | 0.32532 |
| PatchCore | REJECT 2.40317 | PASS 2.12010 | 2.28940 |
| PaDiM | REJECT 11.69598 | REJECT 9.11151 | 8.60072 |
| Enhanced PatchCore | REJECT 1.72368 | REJECT 1.50054 | 1.40787 |

## Measured latency

Thirty matched JPEGs were sent over loopback for each model after warm-up. This condition measures upload, validation, inference, persistence and the HTTP response with localisation disabled. Functional localisation downloads were verified separately. One-time registry discovery and raw per-call stage times are saved with the measurements. RSS is the maximum sampled API process-tree working set while loaded models coexist. These figures describe this local laptop run.

| Model | HTTP p50 (ms) | HTTP p95 (ms) | Inference p95 (ms) | Sequential images/s | Max sampled RSS (MB) |
|---|---:|---:|---:|---:|---:|
| Custom CNN | 51.5 | 58.5 | 30.5 | 20.1 | 689 |
| ResNet18 | 97.9 | 112.6 | 84.6 | 10.2 | 689 |
| PatchCore | 97.6 | 114.3 | 89.6 | 10.4 | 716 |
| PaDiM | 83.9 | 96.2 | 72.3 | 11.8 | 716 |
| Enhanced PatchCore | 88.5 | 108.1 | 83.0 | 11.3 | 716 |

[HTTP results and all 150 timing trials](../results/evidence/phase7-http.json)

## Verification and limitations

All 55 automated tests passed, including the original 47. Isolated cases covered SQLite persistence, checked backup and restore, interrupted-batch recovery, rollback with artifact cleanup, concurrent inspection, authentication expiry and logout, rate limits, invalid inputs, model failures, role and resource checks, CSV protection, and genuine five-model upload and artifact retrieval. Swagger was checked over HTTP.

Pip check passed. The advisory scan prompted upgrades to Pillow 13.0.0 and pip 26.3. The follow-up reported three advisory records for setuptools 81.0.0. The pinned PyTorch wheel requires setuptools below 82. CPU-tagged Torch and Torchvision could not be audited by the public package index. Attachment decoding is restricted to JPEG/PNG. [Sanitised advisory results](../results/evidence/phase7-dependency-audit.json) · [Installed dependencies](../results/evidence/phase7-dependencies.txt)

The charter and all four manifest digests matched. All five checkpoint identities, hashes and saved thresholds matched. The raw inventory contained all 13,358 expected paths with no metadata changes relative to the prior full checksum. Phase 7 did not rehash raw contents or open held-out images. Local Git metadata was initialised with no remotes or commits. The template was unavailable. [Test output](../results/evidence/phase7-tests.txt) · [Integrity evidence](../results/evidence/phase7-integrity.json)

CP1 Gates 1 and 2 remain pending. Formal pixel-level scoring, independent acquisition-condition evidence, guide approval and local stakeholder validation remain open. API contracts are ready for separately authorised local Phase 8 integration. Network deployment security, artifact-capacity limits, and production load testing remain later work.

```text
backend/{config,database,main,manage,schemas,security,services}.py
ai_engine/  app.py  checkpoints/  configs/  dataset/
documentation/  results/evidence/  scripts/  tests/
run_backend.bat  run_demo.bat  requirements.txt
runtime/  (ignored local database and generated assets)
```
