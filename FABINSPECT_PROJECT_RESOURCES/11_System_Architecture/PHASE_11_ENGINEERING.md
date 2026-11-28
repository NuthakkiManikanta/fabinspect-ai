# Phase 11 engineering evidence

## Scope and architecture

Phase 11 is a user-authorised exploratory extension to the completed ten-phase roadmap. It runs on localhost with a software image queue. It models a sequence of inspections and operator decisions. It has no camera, sensor, PLC, conveyor, lighting, calibration, trigger synchronisation or mechanical sorting. Throughput is local software throughput. The charter and original plan remain authoritative for formal approvals.

```mermaid
flowchart TD
    Operator --> React["Production Line and Production History"]
    React --> API["Authenticated FastAPI session, upload, control and export"]
    API --> Queue["SQLite bounded input queue"]
    Queue --> Worker["One scheduler sharing upload inference slots"]
    Worker --> Complete["Complete Fabric Inspection"]
    Complete --> Models["Binary ResNet18, Multiclass ResNet18 and PatchCore"]
    Complete --> Atomic["Atomic inspection, input result link and event"]
    Atomic --> Queue
    Atomic --> Maps["Protected image and localisation artifacts"]
    React --> Poll["1.2 s visible-tab polling"]
    Poll --> API
```

Input options are JPEG/PNG multi-upload, browser folder selection and a fixed validation demonstration. The built-in sequence takes the first permitted validation sample from each of the eight provisional categories plus two normals. It uses matching DEMO_IMAGES copies where available and SHA-256 verified, with the original validation image as fallback. Class captions and filenames select the demonstration roster only. The inspection pipeline receives actual image pixels.

The worker is single-scheduler and shares the existing inference semaphore. Uploads are limited by existing request/image limits, capped at eight per call and 120 images or 120 MiB per session. Four draft/paused sessions and one running session are allowed across the local server. Repeat mode is visible and capped at three cycles. Each cycle has distinct queue positions. The frontend uses bounded recent results and a compact timing series for live polls. Polling resumes after transient network errors. React requires reauthentication after refresh and then rediscovers the active session. Production retains protected originals and generated visuals under the existing artifact retention policy. Staged input bytes are cleared on terminal transitions.

## State machine and schema

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> RUNNING: start with input
    RUNNING --> PAUSING: pause
    PAUSING --> PAUSED: current item finishes
    PAUSED --> RUNNING: resume
    RUNNING --> STOPPING: stop
    PAUSING --> STOPPING: stop
    STOPPING --> COMPLETED: current item finishes
    RUNNING --> COMPLETED: queue exhausted
    IDLE --> COMPLETED: discard remaining queue
    PAUSED --> COMPLETED: stop
    RUNNING --> FAILED: critical persistence error
    RUNNING --> INTERRUPTED: backend restart
    PAUSED --> INTERRUPTED: backend restart
    PAUSING --> INTERRUPTED: backend restart
    STOPPING --> INTERRUPTED: backend restart
```

Duplicate starts and invalid transitions return conflict. An input error produces HOLD and processing advances. Secondary model errors preserve REJECT. Failed or interrupted runs preserve completed links and mark remaining items skipped. Restart does not automatically process those items. Terminal states allow a new session.

```mermaid
erDiagram
    USER ||--o{ PRODUCTION_SESSION : owns
    PRODUCTION_SESSION ||--o{ PRODUCTION_INPUT : queues
    PRODUCTION_INPUT ||--o{ PRODUCTION_ITEM : schedules
    PRODUCTION_SESSION ||--o{ PRODUCTION_EVENT : records
    PRODUCTION_ITEM o|--o| INSPECTION : links
```

SQLite extension 3 backs up the prior database, creates four production tables transactionally, and leaves earlier fields intact. Queue item keys are session, input position and cycle. The inspection ID link is unique and committed with the inspection row and event. Status, history and exports are owner or administrator scoped. Protected production originals and maps require ownership or administrator access. [OpenAPI contract](../results/evidence/phase11-openapi.json) · [Migration evidence](../results/evidence/phase11-migration.json)

## Verification scope

All six frozen checkpoint digests and thresholds were checked. The charter and development split hashes were verified. Built-in sources and controlled runs used only development validation image contents. The previously documented annotation uncertainty, texture shortcuts, false rejections, mask interpretation, pixel validation, generalisation and independent acceptance remain open. Predicted rejection rate is an operational simulation count. CP1 Gates 1 and 2 remain pending. [Integrity record](../results/evidence/phase11-integrity.json)

## Observed software simulation measurements

The three experiment queues used a deterministic sample strategy. The mixed run selected the fixed eight-category demonstration plus two normals, added the first validation Line record, and appended a deliberate corrupt upload. The 30-image run took every 31st manifest record and the 100-image run took every ninth record. Tests were also running on the laptop during these measurements. These are local runs, with cold model initialisation and persistence included where applicable.

| Run | Input and completed | Target/min | Actual/min | Elapsed | PASS / REJECT / HOLD | Median processing | p95 processing | Peak process RSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Mixed demonstration | 12/12 | 120 | 16.0 | 45.0 s | 2 / 9 / 1 | 1,241 ms | 10,954 ms | 654 MiB |
| Sustained 60 | 30/30 | 60 | 25.8 | 69.8 s | 23 / 7 / 0 | 1,900 ms | 5,755 ms | 651 MiB |
| Sustained 120 | 100/100 | 120 | 28.2 | 212.7 s | 87 / 13 / 0 | 646 ms | 7,737 ms | 678 MiB |

Peak process CPU was 249.5%, 220.6% and 183.2% respectively using psutil's per-process convention, where 100% represents one fully occupied logical CPU. The run validated that persisted decisions summed to processed count and every linked inspection ID was unique. No expected inspection was missing. These measurements were not taken under a controlled single-workload benchmark. Throughput does not extrapolate to a production line. [Actual session output](../results/evidence/phase11-experiments.json) · [Measured latency series](../results/graphs/phase11_latency.png)

## Verification artifacts

[Running conveyor](../results/evidence/phase11-running-conveyor.png) · [Completed session and actual maps](../results/evidence/phase11-completed.png) · [Production history](../results/evidence/phase11-history.png) · [Mobile](../results/evidence/phase11-mobile.png) · [Swagger API](../results/evidence/phase11-swagger.png) · [Live backend readiness](../results/evidence/phase11-backend-ready.png) · [Restart screen](../results/evidence/phase11-backend-recovery.png)

[Sanitised live session response](../results/evidence/phase11-browser-session.json) · [Browser restart result](../results/evidence/phase11-browser-recovery.json) · [Browser tests](../results/evidence/phase11-browser-verified-final.txt) · [Python regression](../results/evidence/phase11-python-tests.txt) · [Final production-only regression](../results/evidence/phase11-production-final-tests.txt) · [Frontend tests](../results/evidence/phase11-vitest.txt)

