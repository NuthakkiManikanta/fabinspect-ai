# Requirements traceability

Source: CAPSTONE_CHARTER.md. The rows summarise the charter. All formal verification and approvals remain pending. Phase 1 supplies evidence preparation and audit outputs where applicable.

| Charter ID | Obligation | Phase | Verification or evidence |
|---|---|---|---|
| O1 | Validate beneficiary, problem, boundaries and acceptance. Build image pipeline and reported supervised AUROC. | 1–3 | Validation record, signed scope and AC plan, geometry, slices, confidence and CNN/ResNet metrics |
| O2 | Reproduce normal-only PatchCore, compare at least two approaches and demonstrate vertical slice. | 4–5 | PatchCore and PaDiM trade-off, independent oracle, tests, resource and failure logs |
| O3 | Implement and isolate localisation and compare under the O2 envelope. | 6 | Versioned heatmaps, pixel metrics, ablation and uncertainty |
| O4 | Deploy operable line-side edge inference with inspector UI. | 7–9 | Contracts, configuration, health, telemetry, failure and recovery evidence |
| O5 | Independent cross-category detection/localisation acceptance and impact review. | 10 | All ACs, KPIs and negative tests with independent sign-off |
| FR-1 | Ingest MVTec AD and validate version, provenance, schema, units and quality gates. | 1–2 | Inventory and quality report. Proposed substitution subject to guide approval |
| FR-2 | One-command normal-only PatchCore with independent oracle. | 4–5 | Pinned command, fixtures and independent expected outputs |
| FR-3 | Separately testable versioned localisation. | 6 | Heatmap/mask contract, component tests and control comparisons |
| FR-4 | Edge inference with I/O, error, configuration and telemetry contracts. | 7, 9 | CPU deployment and contract checks, pending local-inference scope approval |
| FR-5 | Line-side inspector with I/O, error, configuration and telemetry contracts. | 7–9 | Inspector workflow and replay traces |
| FR-6 | Complete demonstrable quality-control system. | 9–10 | End-to-end workflow, runbook and demo |
| FR-7 | Detect NT-1, degrade safely and retain recovery evidence. | 7, 9–10 | Scarcity fixture, logs, state and recovery timing |
| NFR-1 | Meet KPI targets under representative and frozen envelopes. | 5–6, 9–10 | Tail, quality and resource reports |
| NFR-2 | Pass all negative tests and surface critical failures. | 9–10 | Per-fixture expected/observed and recovery log |
| NFR-3 | Machine-check capture, geometry, annotations and transformations. | 1–2, 6, 9 | Audit, registration fixtures and end-to-end coordinate checks |
| NFR-4 | Report small, rare and critical slices separately. | 2, 5–6, 10 | Per-slice counts, outcomes and confidence |
| NFR-5 | Version control, automated tests, validated config, interfaces and clean build. | 1–10 | Pinned toolchain, schema, runbook and build/test evidence |
| NFR-6 | Provide logs, health/quality, operator guidance, degraded mode and recovery. | 7–10 | Operator runbook and recovery replay |
| AC-1 | Representative detection and localisation across product categories. | 5–6, 10 | Per-category/slice scores and raw decisions |
| AC-2 | Few defects, hard localisation and latency boundary cases. | 5–6, 9–10 | Controlled stress fixtures and timings |
| AC-3 | Unseen conditions and separate small, rare and critical reports. | 2, 10 | Sealed grouped manifest and independent review |
| AC-4 | Same approved versions, workload, compute and resource budget. | 1, 5–6, 9–10 | Versioned envelope and paired measurements |
| KPI-1 | Image AUROC | 5–6, 10 | KPI_DEFINITIONS.md and baseline/final raw measurements |
| KPI-2 | Pixel IoU / AUROC | 5–6, 10 | KPI_DEFINITIONS.md and baseline/final raw measurements |
| KPI-3 | Inference latency | 5–6, 10 | KPI_DEFINITIONS.md and baseline/final raw measurements |
| KPI-4 | Critical-scene failure rate | 5–6, 10 | KPI_DEFINITIONS.md and baseline/final raw measurements |
| KPI-5 | Cross-condition performance gap | 5–6, 10 | KPI_DEFINITIONS.md and baseline/final raw measurements |
| KPI-6 | Expected Calibration Error | 5–6, 10 | KPI_DEFINITIONS.md and baseline/final raw measurements |
| NT-1 | Too few defects | 1, 9–10 | NEGATIVE_TEST_PLAN.md, fixture records and recovery evidence |
| NT-2 | Localisation harder than detection | 1, 9–10 | NEGATIVE_TEST_PLAN.md, fixture records and recovery evidence |
| NT-3 | Line-side latency | 1, 9–10 | NEGATIVE_TEST_PLAN.md, fixture records and recovery evidence |
| NT-4 | Lighting/occlusion/scale/viewpoint/sensor shift | 1, 9–10 | NEGATIVE_TEST_PLAN.md, fixture records and recovery evidence |
| NT-5 | Aggregate hides small, rare or critical misses | 1, 9–10 | NEGATIVE_TEST_PLAN.md, fixture records and recovery evidence |
| D1 | Approved problem, charter, requirements, boundaries, architecture and source map. | 1, 3 | Charter, traceability, architecture and Gate 1 decision |
| D2 | Reference, fixtures, oracle, tests, results and resource profile. | 4–5 | Pinned executable reference package |
| D3 | Localisation rationale, comparative data, trade-offs and limitations. | 6 | O3 research package |
| D4 | Complete prototype, config, interfaces, telemetry, degraded mode and recovery. | 7–9 | Deployable package and recovery proof |
| D5 | Acceptance harness for ACs, KPIs and negative tests. | 9–10 | Independent runner and recorded outcomes |
| D6 | Versioned repo/protocol, manifest, guides, API and reproducibility docs. | 1, 5, 7–10 | Clean build, evidence manifest and operating docs |
| D7 | Final report, paper/article, poster, portfolio case study, demo and video logs, contribution/viva. | 10 | Publication and assessment package |
| CP1 Gate 1 | Approve problem, scope, evidence and acceptance plan before implementation. | 1 | Guide decision and local validation record |
| CP1 Gate 2 | Demonstrate reproducible reference and integrated vertical slice. | 5 | Review record and demonstrable slice |
| CP2 Gate 3 | Defend contribution with measured trade-offs. | 6 | Controlled comparison and decision |
| CP2 Gate 4 | Demonstrate normal operation, safe degradation and recovery. | 9 | Deployment, failure and recovery review |
| CP2 Final Gate | Pass all targets and guardrails or explicitly hold/revise. | 10 | Independent results and formal disposition |
| Problem validation | Reproduce local limitation with versioned evidence or obtain signed named stakeholder validation before implementation. Revise scope if neither can be achieved. | 1 | Problem-validation record and supporting artifacts |
| Stakeholders | Confirm KL deployment stakeholder and operational decision owner. Beneficiaries are operators and reliability engineers. | 1, 10 | Named roles, signed validation and independent review |
| Dependencies | Confirm dataset, sample, device, tool, reviewer, licence and approval access at review. | 1, 5 | Approved dependency list and any fallback |
| Evidence | Record source/access/licence/custodian/IDs/exclusions/transforms/config and objective/KPI. Check registration and independent grouping. | 1–2, 5–6, 9–10 | Evidence manifest, raw records, frozen partitions |
| Reproducibility | Clean run with pinned toolchain, seeds, configs and scripted runbook. | 1, 5–6, 9–10 | Clean-environment run and exact versions |
| Team | Assign named evidence, modelling, deployment and critical-validation leads and individual proof. | 1–10 | Roles and contribution log |

## CP1 exploratory evidence at Phase 5

This crosswalk supplements the original requirements. [Report](PHASE_5_REPORT.md) and [baseline protocol](BASELINE_EVALUATION_PROTOCOL.md) link the measurements and prerequisites. Formal approval remains pending.

| Charter IDs | Status | Evidence and outstanding requirement |
|---|---|---|
| O1, FR-1, D1 | Exploratory evidence available | Versioned LangFabric audit and fixed development split, CNN and ResNet18 AUROC, failure and texture slices. MVTec AD substitution, named stakeholder and problem-validation evidence pending. |
| O2, FR-2, D2 | Partially verified | Frozen normal-only CPU PatchCore and PaDiM, one-command fitting, analytic oracles, fixed thresholds, benchmark and working local demo. Formal reproduction scope, approved resource envelope and reviewer pending. |
| FR-3, O3, D3 | Blocked | Raw spatial outputs and mask alignment interface exist. Approved RGB decoding and candidate evaluation are pending. |
| FR-4 through FR-6, O4, D4 | Partially verified | Local inspection and batch simulation return PASS, REJECT or HOLD. Representative line-side deployment, interfaces, recovery and integrated evidence remain pending. |
| FR-7, NT-1 | Pending | Approved scarcity trigger, replay and recovery evidence remain pending. |
| NFR-1, AC-1, AC-4, KPI-1, KPI-3 | Exploratory evidence available | Four-model paired validation and laptop p95 comparison. Formal conditions, resource envelope and quality guardrails pending. |
| NFR-2, NFR-6, NT-2 through NT-5 | Partially verified | Invalid or unavailable inference returns HOLD. Case evidence and expectations documented. Full quality gate, stress, recovery and telemetry trials pending. |
| NFR-3, KPI-2 | Blocked | Geometry and preservation checks support exploratory maps. Reviewed mask protocol and formal pixel evaluation pending. |
| NFR-4, AC-2, KPI-4, KPI-5 | Partially verified | Actual texture slices, caption-reported extent and border cases recorded. Critical-case definitions, condition lineage and stress envelope pending. |
| NFR-5, D6 | Partially verified | Versioned configs, frozen hashes, documented CLI, launch instructions and automated tests cover the demo. Final repository, complete API documentation and clean-environment package remain pending. |
| O5, AC-3, KPI-6, D5, D7 | Pending | No independent acquisition-based acceptance or final evidence. Score calibration and final assessment artifacts remain pending. |
| CP1 Gate 1, CP1 Gate 2 | Pending | Local prototype demonstrated. Guide, stakeholder, problem evidence, scope and formal gate records remain open. |
| CP2 Gate 3, CP2 Gate 4, CP2 Final Gate | Pending | Candidate, complete operable system and independent acceptance remain future work. |

## Phase 6 exploratory research evidence

| Charter IDs | Status | Evidence and outstanding requirement |
|---|---|---|
| O3, FR-3, D3 | Exploratory evidence available | Normal-only enhanced candidate, bounded ablations, fixed comparator, grouped evaluation, raw maps and source reports. Formal mask protocol and university approval pending. |
| KPI-1, KPI-3, KPI-6, AC-4 | Partially verified | Paired development AUROC, thirty matched latency trials per condition and separated calibration. Exploratory targets were not achieved. Representative envelope and acceptance evidence pending. |
| KPI-2, KPI-4, KPI-5, AC-3 | Blocked | No approved pixel decoder, critical-case contract or independent acquisition lineage. |
| CP1 Gates 1 and 2, CP2 Gate 3 | Pending | See Phase 6 report and original acceptance contracts. |

## Phase 7 exploratory engineering evidence

| Charter IDs | Status | Phase 7 evidence and remaining work |
|---|---|---|
| FR-4 to FR-6, O4, D4 | Partially verified | Local API, SQLite, protected model and artifact routes, safe inspection, request logs and analytics. React, representative deployment and formal operating validation remain open. |
| NFR-2, NFR-5, NFR-6, NT-3 | Partially verified | Role tests, rollback, interrupted batch recovery, bounded uploads, SQLite backup and restore, runtime inventory, and real loopback HTTP. Production recovery and load evidence remain open. |
| KPI-3, AC-4 | Exploratory evidence available | Matched HTTP, stage and persistence timings on the laptop. Formal resource envelope and quality comparison remain open. |
| KPI-2, AC-3, O5 | Blocked | Pixel mask protocol and independent capture-condition evidence remain unavailable. |
| CP1 Gates 1 and 2 | Pending | No new approvals or stakeholder sign-off. |

See [Phase 7 engineering record](PHASE_7_ENGINEERING.md) and [Phase 7 report](PHASE_7_REPORT.md).

## Phase 8 frontend traceability

The [Phase 8 frontend engineering notes](PHASE_8_ENGINEERING.md) map operational screening, exploratory localisation, traceability, research visibility, access control and accessibility to implemented API routes and tests.

## Phase 9 traceability

- Provisional multiclass response and image-only inference map to Phase 9 checkpoint, format, filename independence, and authenticated API tests.
- Separation and annotation traceability map to the reproducible candidate scan, the selected-image counts, and related-group exclusions.
- Manual review and operational boundaries map to score policy, invalid-upload regressions, and real browser checks.
- Development metrics and the texture, label sensitivity, and normal-image diagnostics map to the [Phase 9 engineering evidence](PHASE_9_ENGINEERING.md).

## Phase 10 traceability

- Complete fabric inspection maps to the one-upload browser contract, authoritative binary decision, secondary failure handling, role checks and protected map access.
- Traceable results map to SQLite extension migration, backup and rollback, history filters, batch processing, operational analytics and CSV verification.
- Development evaluation maps to the frozen 955-image validation run, per-image predictions and confusion matrices.
- The [Phase 10 engineering record](PHASE_10_ENGINEERING.md) indexes the implementation, tests and remaining limitations.

## Phase 11 extension traceability

Production control transitions, bounded queues, actual inference, protected previews and artefacts, database restore and restart recovery are mapped to the production API and automated regression. Measured local throughput, browser screenshots and remaining limits are indexed in the [Phase 11 engineering evidence](PHASE_11_ENGINEERING.md).

## Phase 12 traceability

The [Phase 12 engineering record](PHASE_12_ENGINEERING.md) maps performance to matched development samples, detector and type preservation to fresh model equivalence, the protected runtime to defensive regressions and dependency evidence, and usability to scoped browser checks.

## Phase 13 evaluation and acceptance disposition

The [Phase 13 engineering record](PHASE_13_ENGINEERING.md) indexes this evidence. The original targets and approval conditions still govern formal acceptance.

| Charter ID | Phase 13 status and evidence |
|---|---|
| O1 | Partial. Grouped LangFabric manifests, supervised results and uncertainty recorded. Local problem validation and scope approval pending. |
| O2 | Partial. Normal-only PatchCore and PaDiM reproducible in the existing environment and compared with CNN and ResNet18. Independent oracle sign-off pending. |
| O3 | Partial. Versioned isolated maps and enhanced comparison available. Pixel accuracy and contribution approval blocked. |
| O4 | Partial. Local CPU service, inspector and simulated line operational with recovery tests. Formal line-side edge operation and its representative envelope pending. |
| O5 | Blocked. Approved independent acquisition, reviewer, labels and sign-off pending. |
| FR-1 | Partial. LangFabric provenance, counts and grouping verified. MVTec AD remains the charter requirement until the guide approves the substitution. |
| FR-2 | Partial. Pinned normal-only reference, fixtures, tests and repeatable run. Independent oracle approval pending. |
| FR-3 | Partial. Separately invoked anomaly maps with original dimensions. Validated mask contract pending. |
| FR-4 | Partial. Local API schemas, readiness, inference status and telemetry verified. Edge and signed I/O conditions pending. |
| FR-5 | Partial. React inspector and replayable local production history verified. Line-side operating validation pending. |
| FR-6 | Exploratory demo verified. Browser, persistence, exports and simulation evidence available. Formal scope and operating validation pending. |
| FR-7 | Partial. HOLD, operator review, logs and recovery exercised. Approved defect-scarcity detection and guardrail remain open. |
| NFR-1 | Partial. Matched local benchmark repeated. Original quality, latency and representative-resource targets remain applicable. |
| NFR-2 | Partial. Controlled invalid-input, inference and recovery paths exercised. Full negative-test envelope pending. |
| NFR-3 | Partial. Source geometry and output alignment checked. Mask semantics and representative acquisition metadata pending. |
| NFR-4 | Partial. Texture, rare-type, caption-extent and border results recorded. Independent critical-scene definitions pending. |
| NFR-5 | Partial. Python and npm dependency records, source digest, API schema and repeatable tests available. Repository HEAD and a clean rebuild from scratch are outstanding. |
| NFR-6 | Partial. Health, audit, bounded processing, explicit review and restart recovery verified locally. Formal recovery targets pending. |
| AC-1 | Partial. Development detection and map geometry measured across textures. Representative independent localisation blocked. |
| AC-2 | Partial. Rare labels, difficult scene proxies and queue/error fixtures recorded. Approved stress envelope pending. |
| AC-3 | Blocked. Acceptance data remains sealed. Approved independent capture conditions, reviewer and label protocol unavailable. |
| AC-4 | Partial. Frozen matched development runs recorded. Guide-approved resource envelope remains pending. |
| KPI-1 | Not met in the controlled Phase 6 comparison. Formal verification remains blocked. |
| KPI-2 | Blocked by mask semantics and pixel ground truth. |
| KPI-3 | Not met in the controlled Phase 6 comparison. Production software throughput measures a separate operating scenario. |
| KPI-4 | Blocked by missing approved critical-scene definition and labels. |
| KPI-5 | Blocked by missing independent acquisition lineage and conditions. |
| KPI-6 | Not met in the controlled Phase 6 comparison. Enhanced ECE exceeded reference ECE. |
| NT-1 | Partial. Rare-class counts and a small pilot are recorded. Approved scarcity threshold, guard and recovery trace pending. |
| NT-2 | Partial. Secondary failures preserve REJECT with review status. Hard-localisation quality requires approved masks. |
| NT-3 | Partial. Local pacing, queue controls, recovery and timings observed. Real line-side deadline and safe operating envelope pending. |
| NT-4 | Blocked. Guide-approved condition and shift protocol, representative captures and independent labels unavailable. |
| NT-5 | Partial. Texture and rare-type outcomes reported separately. Guardrails and independent critical outcomes pending. |
| D1 | Partial. Charter, source map, architecture and traceability available. Approved problem/scope and Gate 1 signature pending. |
| D2 | Partial. Reference package, fixtures and performance evidence available. Independent expected-output review pending. |
| D3 | Partial. Localisation rationale, comparative data and limitations measured. Pixel ground truth and research approval pending. |
| D4 | Partial. Complete local prototype, configured API, UI, database and recovery evidence available. Formal edge qualification pending. |
| D5 | Blocked for acceptance. Development harness and protocol exist. Approved independent cases, runner and disposition pending. |
| D6 | Partial. Source digest, schema, hashes, lock files, run guides and evidence index available. Clean build from scratch and commit record remain open. |
| D7 | Pending. Formal assessment materials, signatures, individual evidence, report, article, and viva are outside this evaluation. |
| CP1 Gate 1 | Pending guide approval, stakeholder/problem evidence, signed scope and acceptance plan. |
| CP1 Gate 2 | Pending formal review of reference, prototype and reproducibility. |
| CP2 Gate 3 | Pending guide review of measured contribution and trade-offs. |
| CP2 Gate 4 | Pending formal operating, safe-degradation and recovery review. |
| CP2 Final Gate | Pending independent acceptance, guardrails and formal disposition. |
| Problem validation | Pending versioned local failure evidence or named signed validation. |
| Stakeholders | Pending named local stakeholder, decision owner and approval. |
| Dependencies | Local assets and environment inventoried. Approved scope, representative acquisition, independent access and reviewer pending. |
| Evidence | Development hashes, source links, model metadata, grouping and predictions captured. Acceptance custody and independent labels remain pending. |
| Reproducibility | Existing environment reproduced evaluation, tests, build and restore. Clean-room validation and commit identity pending. |
| Team | Assigned duties and actual individual contributions remain subject to the human records and signatures. |

