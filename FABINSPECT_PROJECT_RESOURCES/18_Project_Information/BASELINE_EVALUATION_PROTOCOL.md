# Baseline evaluation protocol

## Frozen reference and isolation

The frozen baseline record is [evaluation.json](../results/metrics/phase5/evaluation.json). It records the four artifact SHA-256 digests, saved thresholds, dataset manifest digests, architecture, feature configuration, runtime and measured results. Recompute and check the record with `scripts/evaluate_baselines.py`. It rejects a changed fingerprint or operating point when the freeze record is present. The baseline analytical nearest-neighbour and Mahalanobis fixtures are in `tests/test_phase4_anomaly.py`. Binary known-answer examples and the grouped paired identity check are in the automated suites.

Use only the fixed training and validation data to develop, select or calibrate candidates. Freeze the candidate, thresholds, preprocessing, evaluation code, resource settings and baseline hashes before opening held-out image contents. The known groups reduce duplicate leakage. Independently sourced acquisition groups and named reviewers are still required for AC-3. Keep acquisition-condition metadata and avoid treating transformations of existing scenes as independent evidence.

PatchCore is the proposed O2 architectural comparator for the enhanced PatchCore study. Include PaDiM and the stronger ResNet18 classifier on image-level metrics. ResNet18 led the frozen validation comparison. Treat these choices as exploratory and seek guide agreement on the formal comparator, dataset substitution and resource envelope.

## Metric and measurement contract

Apply each frozen model threshold to its original score stream using greater than or equal. The anomaly thresholds were chosen by maximum validation balanced accuracy, with the higher threshold preferred on ties. Phase 3 saved its own validation-derived thresholds. Reuse them. Report accuracy, balanced accuracy as the mean of sensitivity and specificity, precision, recall, F1, specificity, AUROC, AP, FPR, FNR and ordered TN/FP/FN/TP. Report undefined slices explicitly. List denominators and representative errors. Compare common predictions across all four models.

Use 1,000 paired percentile bootstrap draws with seed 42. Sample the known validation related groups with replacement. Use common group multiplicities across models and discard draws missing a class. Report 2.5th and 97.5th percentiles for metrics and paired differences. These intervals are conditional on frozen scores and a development set also used for threshold selection. Group identifiers approximate image relatedness. They do not establish acquisition independence. Multiple pairwise estimates are descriptive and unadjusted.

For each timing condition, hold host, runtime, threads and input IDs fixed. Warm the loaded model, then run at least 30 batch-one trials, recording monotonic time, raw observations, failures, latency percentiles and resource measurements. Phase 5 uses six Torch threads and 30 images, balanced for the timing workload. It measures file decode to model decision and reports artifact load separately. Upload validation and optional heatmap drawing are separate application costs. Report p50, p95, p99 and failure counts. CPU time is process CPU divided by wall time, expressed as a one-core equivalent. Windows working set is a sampled process-wide resident measure that includes loaded libraries. Laptop performance is exploratory.

## KPI references proposed for approval

All charter targets remain in [KPI definitions](KPI_DEFINITIONS.md). Recompute every reference on the same final evidence and workload as the candidate whenever the corresponding prerequisite is met.

| KPI | Proposed frozen comparator and metric | Status |
|---|---|---|
| KPI-1 | Frozen Phase 4 PatchCore for O2 image AUROC. Also report the stronger frozen ResNet18 and PaDiM. | Exploratory evidence available. Benchmark substitution and final partition pending. |
| KPI-2 | Same PatchCore artifact, raw aligned pixel scores and a prespecified validation-derived binary operating point. | Blocked by approved mask decoder, valid-pixel rules and guide-approved aggregation. |
| KPI-3 | Frozen PatchCore batch-one p95 at equal or better functional quality. Retain all four laptop timings. | Exploratory evidence available. Representative hardware and non-inferiority margin pending. |
| KPI-4 | Frozen PatchCore critical-scene failure rate, using agreed critical defects, missed detection or failed review escalation. | Blocked by approved critical case taxonomy, operating expectations and evidence. |
| KPI-5 | Frozen PatchCore best-minus-worst condition gap, using predeclared eligible conditions and metric. | Blocked by condition lineage, sample minimums and approved gap definition. |
| KPI-6 | Frozen PatchCore plus a versioned development-fitted score-to-probability calibration procedure. Lock calibration slice and bins before final evaluation. | Blocked by calibration and final evidence. Raw anomaly scores have no ECE. |

Localisation evaluation must receive an approved, versioned decoder returning a binary foreground and valid-pixel map. `align_for_evaluation` validates geometry and protocol identity. Approval must cover intermediate RGB values, ignore pixels, alignment, aggregation, empty-mask behaviour and any per-image threshold assembly. Candidate region outlines are only exploratory.

## Critical failures, negative tests and acceptance

Agree critical defect types, failure severity, maximum acceptable missed-defect rates, review policy, minimum support, scene independence criteria and p95 budget with the guide and named stakeholder. Proposed critical failures include accepting a critical defect, committing a stale or invalid inspection, failing to flag inadmissible inputs, or silently hiding an inadequately supported subgroup. The demo returns HOLD when inspection fails and logs actionable error details in the session. Full recovery and replay evidence remain pending.

Run the five scenarios in the [negative test plan](NEGATIVE_TEST_PLAN.md). NT-1 requires scarcity detection and review. NT-2 requires a localisation quality gate. NT-3 requires delay detection and idempotent replay. NT-4 requires safe handling of unvalidated input conditions. NT-5 requires per-slice guardrails that surface critical misses. Retain fixture inputs, expected and observed results, versioned artifacts, failure and recovery evidence.

After final freeze, an independent reviewer verifies scope approval, problem validation, named stakeholders, scene separation, raw outputs and metrics under AC-1 through AC-4. Report all six KPIs, each negative test, uncertainty, resources and deviations. Record approval, hold or rescope under the original charter.
