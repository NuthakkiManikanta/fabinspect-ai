# Phase 7 backend engineering record

## Scope and requirements

The original capstone charter remains authoritative. Gate 1, Gate 2, problem validation, scope approval, an approved mask decoder and independent acquisition-condition evidence remain pending. The department's Cluster A final report template was not found in the workspace. This record applies the supplied engineering requirements and is not the final university report.

| Requirement | Implementation | Verification |
|---|---|---|
| P7-1 Local, versioned service | FastAPI 1.0.0 application contract, Uvicorn loopback launcher, OpenAPI, structured safe errors and request IDs | Startup, readiness, Swagger, real HTTP |
| P7-2 Five immutable model assets | Read-only hash-checked registry, default ResNet18, enhanced research candidate, typed response and genuine PASS/REJECT/HOLD | All artifacts, threshold and probability checks |
| P7-3 Persistent workflow | SQLite with foreign keys, schema version, transactions, UTC, per-item batch recovery | Repeat start, restart, mixed upload, simulated dependency failure and backup |
| P7-4 Access and data protection | Argon2id, expiring bearer sessions, roles, ownership, rate and resource limits | Auth, expiry, revocation, restrictive CORS, safe failures, CSV and artifact permissions |
| P7-5 Operational evidence | Actual analytics, request and model timings, raw HTTP benchmark and protected telemetry | 30 matched single-input trials per model, resource snapshots and exports |
| P7-6 Reproducibility | Pinned direct requirements, actual dependency inventory, isolated verification and asset hashes | pip check, advisory scan, complete test suite and raw integrity evidence |

## Contracts and asset register

Authenticated requests use `Authorization: Bearer <token>`. The token is returned by login and revoked by logout. Store it in frontend memory for local development. It has no cookie or refresh flow. ADMIN manages users and reads system details. OPERATOR submits inspections and can see only their own records. VIEWER can view records and export them for the intended single-site dashboard. ADMIN and VIEWER perform cross-operator reads deliberately. No API route accepts a checkpoint path or uploads model weights.

Inspection accepts multipart `image` with optional `model`. Batch uses repeated `images` parts. Validation errors are HTTP 422 and excessive request bodies return 413. An accepted invalid or unavailable inspection returns a persisted HOLD in an HTTP 201 response. If SQLite cannot commit, return a safe 503 without a successful decision. Each response includes a request ID. Localisation references require authenticated GET requests. Originals are not retained by default. Null scores or probabilities indicate unavailable values. See the [generated OpenAPI contract](../results/evidence/phase7-openapi.json).

Checkpoint IDs and versions are backed by the Phase 5 freeze and Phase 6 research artifact SHA-256. Restore them from the original trusted checkpoint archive or reproduce them using Phases 3, 4 and 6, then compare digests. The Phase 6 Enhanced PatchCore validation AUROC is about 0.862 on its grouped development set and p95 is about 85.6 ms under the Phase 6 timing protocol. The candidate missed its preliminary targets. Model listings label the evidence set and comparison additionally shows the common Phase 6 development results. Keep original LangFabric data and manifests under their existing acquisition and checksum processes. The API has no dataset path routes.

## Context and trust boundary

```mermaid
flowchart LR
  O[Local operator] --> S[Streamlit demo]
  O --> B[Local HTTP client]
  subgraph Local service trust boundary
    B --> A[FastAPI and access control]
    A --> H[Verified model registry]
    A --> P[(SQLite)]
    A --> R[Generated artifact directory]
    H --> C[Hash-pinned checkpoints]
  end
  S --> H2[Shared inference code]
  H --> H2
```

## Components and data flow

```mermaid
flowchart TD
  M[Bounded multipart body] --> R[Versioned routes]
  R --> S[Authentication and role checks]
  S --> I[Inspection service]
  I --> V[Shared image validation and prediction]
  V --> D[Decision and optional spatial outputs]
  D --> F[Generated artifact files]
  D --> Q[SQLAlchemy transaction]
  Q --> E[Inspection, audit and event rows]
  E --> A[Scoped history and analytics]
```

## Inspection sequence

```mermaid
sequenceDiagram
  participant Client
  participant API
  participant Model
  participant DB
  Client->>API: Bearer token and image
  API->>DB: Verify session and active role
  API->>Model: Verified model and validated image
  Model-->>API: Score, saved threshold and optional maps
  API->>DB: Commit result plus audit and event
  DB-->>API: Commit or failure
  API-->>Client: Persisted result or structured failure
```

## Database and state

```mermaid
erDiagram
  USERS ||--o{ SESSIONS : has
  USERS ||--o{ INSPECTIONS : submits
  USERS ||--o{ INSPECTION_BATCHES : submits
  USERS ||--o{ AUDIT_LOGS : triggers
  INSPECTION_BATCHES o|--o{ INSPECTIONS : groups
```

System events retain request correlation without storing passwords or bearer material. Inspection list fields are indexed separately. Full response fields are stored as a typed JSON snapshot, including optional scores, generated artifact references and error codes. SQLite schema version 1 uses WAL, foreign keys and busy timeout. An interrupted batch retains each committed item and its counts.

```mermaid
stateDiagram-v2
  [*] --> Accepted
  Accepted --> PASS: valid normal and committed
  Accepted --> REJECT: valid defective and committed
  Accepted --> HOLD: safe failure and committed
  Accepted --> ServiceFailure: commit unavailable
  PROCESSING --> COMPLETED: batch finished
  PROCESSING --> INTERRUPTED: failure or single-worker restart
```

## Architecture decisions and residual risk

- **FastAPI versus Flask.** FastAPI provides multipart contracts, typed responses and generated OpenAPI for Phase 8. Flask would require adding schema and OpenAPI extensions.
- **SQLite versus PostgreSQL.** SQLite reduces operational dependencies and CPU overhead for a local single-worker prototype. PostgreSQL is the future option for ordinary concurrent deployment and stronger operational management.
- **Bounded synchronous work versus a job queue.** Two in-flight uploads and sequential items per batch avoid a broker and keep failure semantics visible. Queue admission and body-read timeouts are enforced. The server does not forcibly terminate an in-flight model call. Use worker isolation and job cancellation before wider deployment.
- **Opaque server-side sessions versus JWTs.** Hashed bearer-token digests allow immediate revocation with no signing key. Argon2id hashes user passwords. A global local login throttle limits hashing load. Use TLS, deployment-specific identity and a distributed throttle before network deployment.
- **Filesystem artefacts versus blobs.** Generated UUID directories keep large maps out of SQLite. The route validates IDs and types, checks ownership, disallows arbitrary paths and returns attachments. Best-effort cleanup handles partial writes. Startup retention clears expired references. Back up artifacts separately if they are needed.
- **Threats addressed.** Actual JPEG/PNG decoding is allowlisted and bounded by file and body sizes, pixel count, request concurrency, and finite-score validation. Parameterized queries, ownership checks and CSV formula guarding address unintended data access. The registry verifies frozen hashes before deserialization and uses the existing weights-only loader. Trust still depends on local file permissions and authentic frozen evidence. Database failures return safe errors. Audit records are local and lack tamper-evident external retention.
- **Deployment limits.** Local HTTP has no TLS and is intended for the same machine. Do not expose the service remotely. Storage usage can grow between restarts and CPU resource measurements do not establish manufacturing capacity. See dependency scan evidence for residual advisories and unaudited variants.

AI assistance generated and tested Phase 7 code and documentation. Reported evidence comes from actual test and HTTP runs. No unverifiable team contributions or formal approvals are recorded.
