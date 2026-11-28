# Phase 10 engineering evidence

## Complete inspection architecture

The existing React console defaults to **Complete Fabric Inspection**. One authenticated multipart request sends the image to FastAPI. The orchestration validates and decodes the image, then reuses RGB pixels across the cached models. The existing protected artifact endpoint serves PNG maps and overlays and the NumPy spatial map. Original preview displays locally during an upload and is persisted only when the existing retention setting is enabled.

```mermaid
flowchart TD
    UI["React upload and Inspect Fabric"] --> API["FastAPI authentication and upload controls"]
    API --> Decode["Validate JPEG or PNG and decode RGB"]
    Decode --> B["Binary ResNet18 saved threshold"]
    Decode --> H["HOLD on invalid input"]
    B --> H
    B --> P["PASS, bypass secondary models"]
    B --> R["REJECT, manual quality inspection"]
    R --> Types["Multiclass ResNet18 or Unknown"]
    R --> Maps["PatchCore maps, Enhanced optional"]
    Types --> Store["Preserve REJECT and persist results"]
    Maps --> Store
    H --> Store
    P --> Store
    Store --> SQL["SQLite history, exports and analytics"]
    Store --> Art["Authenticated map retrieval"]
```

FastAPI uses the existing POST inspection and batch routes with optional multipart mode and localiser fields. API callers that omit mode retain individual inference. React selects Complete by default and provides Individual model as an explicit option. A secondary failure records an unavailable stage and safe explanation. Every REJECT and HOLD requests manual review. The localiser's image-level score cannot change the detection decision. The interface shows a real in-flight state and observed stage durations in the response. The synchronous API does not stream interim stages.

The response retains the original decision, score, threshold, predicted_class and model_version fields. Complete records add type, abstention status and threshold, classification score semantics, model versions, provenance, localisation stage status, timings and recommended action. [Versioned OpenAPI contract](../results/evidence/phase10-openapi.json)

## SQLite migration and persistence

Extension version 2 retains base schema version 1 for existing tools. A SQLite online backup is created before a transactional migration adds the extension marker and indexes on inspection JSON fields. Existing rows retain their values. Combined payloads include timestamps, scores, models, statuses, durations, asset links and review flags. Old records display Not Available for missing type fields. The existing retention and protected access model applies to artifacts. Stored processing duration covers work through the first database flush. HTTP transfer and final commit time are outside that measure.

The live comparison found zero changed or missing rows across 1 user, 3 sessions, 6 inspections, 15 audit rows and 6 system events. The existing database had no batch rows at migration. Both database and backup passed SQLite integrity checks. An isolated populated database verified backup restoration, rollback on an injected migration error and idempotence. An isolated browser backend restart retained inspection records, artifacts and the signed-in session. [Migration evidence and backup filename](../results/evidence/phase10-migration.json)

## Full validation evaluation

Frozen development set only. 955 images comprise 873 labeled normal and 82 labeled defective. Binary ResNet18 passed 791 normal images, rejected 82 normal images, rejected 79 defective images and passed 3 defective images. No validation image returned HOLD. Detection accuracy was 91.10%, precision 49.07%, recall 96.34% and F1 65.02%.

| Supported provisional type | Validation support | Rejected and correctly typed | Incorrect types among rejects | Unknown among rejects |
|---|---:|---:|---:|---:|
| Bad Edge | 12 | 12 | 0 | 0 |
| Scratch | 11 | 11 | 0 | 0 |
| Knot Yarn | 9 | 7 | 0 | 0 |
| Broken Warp | 4 | 4 | 0 | 0 |
| Wrong Draw | 3 | 3 | 0 | 0 |
| Backfold | 9 | 9 | 0 | 0 |
| Repair Mark | 6 | 6 | 0 | 0 |
| Dirty, D12 subset | 10 | 9 | 0 | 0 |
| **Total** | **64** | **61** | **0** | **0** |

Among 79 rejected defective images, 61 matched an in-scope provisional type, 13 of 18 excluded or unsupported defects returned Unknown and 5 were assigned a supported type. The latter assignments fall outside the experiment's supported label protocol. Among the 82 false rejects on normal images, 54 received a defect type and 28 returned Unknown. The three missed supported defects were two Knot Yarn and one Dirty. The correct combined decision-and-category rate was 61/64 (95.31%) for supported categories and 61/82 (74.39%) across all defect images under the supported label protocol. All 161 REJECT results produced an actual heatmap, overlay and raw spatial map. All 161 required manual review. Warm CPU orchestration, including image decoding and map rendering and excluding HTTP transfer and persistence, had median/p95 56.7/283.0 ms across all 955 uploads and 191.2/386.6 ms for REJECT.

Phase 9 texture-only accuracy was 85.94%. Provisional caption conflicts, same-texture shortcuts, sparse class counts and missing acquisition independence still apply. The uncalibrated softmax threshold cannot guarantee recognition of unsupported defects. The RGB mask protocol and formal pixel-level validation remain open. [Evaluation and per-image results](../results/evidence/phase10-evaluation.json) · [Confusion matrices](../results/graphs/phase10_confusion.png)

## Model assets and workflow verification

Six checkpoint identities and stored thresholds matched their Phase 9 records. Binary ResNet18 performs stage one, Multiclass ResNet18 performs stage two, and standard PatchCore performs stage three. Enhanced PatchCore remains a research choice. CNN and PaDiM remain available for individual work. The charter and development manifest digests matched. Held-out image, caption and mask contents were not opened. [Integrity evidence](../results/evidence/phase10-integrity.json)

The browser workflow exercised all eight categories, an intentionally included missed defect, unsupported or excluded defect examples, manual review, corrupt upload HOLD, both controlled secondary failures, standard and enhanced maps, mixed batch, persisted dashboard, filtered history, CSV download, mobile width, protected navigation, and backend restart. The original five-model workflow and standalone typing were retained. [Browser output](../results/evidence/phase10-browser-results.json) · [Screenshots and browser log](../results/evidence/phase10-browser-tests-final.txt) · [Python tests](../results/evidence/phase10-python-tests.txt) · [Frontend tests](../results/evidence/phase10-vitest.txt) · [Build](../results/evidence/phase10-build.txt)

Phase 10 completes the authorised ten-phase exploratory plan. CP1 Gates 1 and 2, formal annotation validation and independent acceptance remain pending. Planned future work requires separate authorisation.

## Browser captures

[Upload](../results/evidence/phase10-upload.png) · [PASS](../results/evidence/phase10-pass.png) · [REJECT](../results/evidence/phase10-reject.png) · [Enlarged overlay](../results/evidence/phase10-localisation-enlarged.png) · [Unknown type](../results/evidence/phase10-unknown.png) · [HOLD](../results/evidence/phase10-hold.png) · [Batch](../results/evidence/phase10-batch.png) · [Dashboard](../results/evidence/phase10-dashboard.png) · [History](../results/evidence/phase10-history.png) · [Mobile](../results/evidence/phase10-mobile.png) · [Filtered CSV](../results/evidence/phase10-browser-filtered.csv)
