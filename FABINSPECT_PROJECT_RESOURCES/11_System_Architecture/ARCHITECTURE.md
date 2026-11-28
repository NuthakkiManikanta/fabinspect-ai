# Proposed software architecture

Versioned input and labels → validator → preprocessing and geometry metadata → frozen PatchCore or candidate → image score and heatmap → threshold and quality decision → API and event records → inspector UI and replay. Preserve original coordinates and record resize/tiling transforms for mask alignment.

API design will version input IDs, image dimensions, model/config versions, timing and status. Emit explicit invalid, unavailable, out-of-envelope and review states. Keep trace IDs, retriable failure logs, idempotent replay, health signals and versioned bundle rollback. Hold affected output pending recovery. Simulate workloads from archived files on the approved CPU envelope. Document interfaces in Phases 7–9. This design assumes approved scope changes.

## Phase 10 combined inspection

The React inspection page defaults to one-upload complete inspection. The API preserves Binary ResNet18 as the decision authority, applies provisional type classification and PatchCore visualisation only on REJECT, and persists secondary failures without changing that decision. SQLite extension version 2 adds indexed fields for history and analytics around the existing record payload. See the [Phase 10 API, schema and workflow record](PHASE_10_ENGINEERING.md).

## Phase 11 exploratory production simulation

A bounded local worker runs the existing Complete Fabric Inspection pipeline for authorised production-session input, commits item links with each inspection, and exposes owner-scoped status and exports. React displays confirmed queue and inspection events with a reduced-motion virtual conveyor. See the [Phase 11 extension architecture and schema](PHASE_11_ENGINEERING.md).

## Phase 12 runtime changes

Production wakes on committed control actions and sleeps between scheduled inspections. PNG artifact encoding uses a faster lossless level. React loads protected routes and chart code on demand. The database schema remains extension 3 and the existing inspection and production OpenAPI contracts are preserved. See the [Phase 12 performance and defensive review](PHASE_12_ENGINEERING.md).

## Phase 13 verification scope

The development evaluation exercises the existing Binary ResNet18 → provisional Multiclass ResNet18 → standard PatchCore orchestration. PASS bypasses both secondary stages. REJECT persists its secondary status and original-resolution map artifacts, with independent review required under the existing operating policy. [Phase 13 engineering evidence](PHASE_13_ENGINEERING.md) links the current OpenAPI snapshot, SQLite extensions and restore results, frozen model asset register, measured performance and protected artifact checks.
