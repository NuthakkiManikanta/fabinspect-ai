# Phase 5 evaluation and CP1 working application

2026-11-27. The local Streamlit vertical slice and the frozen development evaluation are complete. CP1 Gate 1 and formal CP1 Gate 2 approval are pending.

## Four-model validation

The same 955 fixed validation images, including 873 normal and 82 defective, were scored using the existing prediction files. All Phase 4 validation headline figures and prior p95 values matched saved evidence. All four original artifacts, thresholds and configurations were frozen. The updated latency values below come from a new common timing run.

| Model | AUROC (95% interval) | AP | Accuracy | Balanced acc. | Precision | Recall | F1 | Specificity | FPR | FNR | TN/FP/FN/TP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Custom CNN | 0.867 (0.813–0.913) | 0.615 | 0.791 | 0.764 | 0.252 | 0.732 | 0.375 | 0.796 | 0.204 | 0.268 | 695/178/22/60 |
| ResNet18 | 0.984 (0.973–0.993) | 0.908 | 0.911 | 0.935 | 0.491 | 0.963 | 0.650 | 0.906 | 0.094 | 0.037 | 791/82/3/79 |
| PatchCore | 0.871 (0.819–0.915) | 0.645 | 0.901 | 0.807 | 0.449 | 0.695 | 0.545 | 0.920 | 0.080 | 0.305 | 803/70/25/57 |
| PaDiM | 0.854 (0.802–0.901) | 0.588 | 0.822 | 0.792 | 0.292 | 0.756 | 0.422 | 0.828 | 0.172 | 0.244 | 723/150/20/62 |

ResNet18 led validation AUROC. Its paired difference from PatchCore was 0.113 (95% interval 0.072 to 0.161). PatchCore's difference from PaDiM was 0.017 (-0.019 to 0.055), so this comparison does not resolve their ordering. The 1,000 shared resamples use 877 known related groups. Intervals are conditional on archived validation predictions and frozen thresholds. Grouping does not establish acquisition independence, and the multiple paired intervals are unadjusted.

## Laptop benchmark

Thirty identical single-image trials per model after three warm-ups, on six Torch CPU threads. Steady-state time covers file decode through decision and excludes checkpoint loading and optional heatmap drawing. CPU utilisation is a one-core-equivalent process measure. Sampled Windows working set includes the process and its libraries.

| Model | Mean ms | Median ms | p95 ms | Preprocess / model / postprocess mean ms | Load ms | Sampled process RSS MB | CPU core eq. | Artifact MB | Training or fit |
|---|---:|---:|---:|---|---:|---:|---:|---:|---|
| Custom CNN | 10.9 | 10.8 | 11.9 | 8.74 / 2.09 / 0.02 | 5.2 | 466.4 | 6.02 | 0.11 | 423.4 s classifier training |
| ResNet18 | 35.9 | 35.5 | 40.0 | 10.11 / 25.71 / 0.02 | 159.2 | 531.8 | 5.99 | 44.79 | 314.1 s classifier training |
| PatchCore | 38.7 | 39.0 | 42.2 | 10.48 / 28.10 / 0.05 | 141.6 | 535.3 | 5.93 | 14.69 | 179.5 s reference fitting |
| PaDiM | 32.9 | 32.9 | 35.7 | 9.82 / 22.96 / 0.04 | 143.6 | 526.3 | 5.95 | 40.77 | 181.3 s reference fitting |

PatchCore and PaDiM per-model fitting durations each allocate 173.1 seconds of common backbone work. Their joint fit took 187.8 seconds. The ResNet18 training total includes its own cached feature extraction. No manufacturing edge throughput is inferred.

## Failure analysis

Validation samples described in the captions as tiny total nine. PatchCore missed all nine, PaDiM missed four and both supervised models missed two each. These are original reported extents and remain separate from severity or approved pixel annotations. In T1, PatchCore flagged 36 of 93 normal images and PaDiM flagged 83. Both anomaly models missed all four T16 defects. Four textures have zero validation defects, so their defect recall and AUROC are undefined. The full per-texture results and per-image errors are retained.

In the convenience border probe, PatchCore maxima were in the outer grid band for 16 of 16 false positives and 16 of 16 texture-matched true negatives. PaDiM counted 4 of 10 vs 5 of 10. The probe shows that edge peaks can occur on normal variation and does not show an association with false positives in these selected pairs. The Phase 6 research plan should test boundary handling and multiscale features as controlled ablations, track small-defect misses and preserve the frozen comparator.

[Thirteen graphs](../results/graphs) · [Unified metrics, raw timings, failure cases and frozen hashes](../results/metrics/phase5)

## Streamlit vertical slice

The dashboard, fabric inspection, defect localisation, model comparison, batch inspection and dataset/research pages are implemented. The one-click launcher started a localhost server and the health endpoint returned `ok`. The in-app browser rendered the dashboard and showed live anomaly scores, original images, heatmaps, overlays and download controls. The automated Streamlit session exercised classifier and batch inspection. No browser upload or download was exercised. The four model integrations and batch CSV were independently checked in tests.

Open [FabInspect AI](http://localhost:8501) or double-click `run_demo.bat`. [Exact fallback command and user guide](DEMO_USER_GUIDE.md)

## Verification, traceability and outstanding work

Ran 34 tests in 25.970s. Pip check passed. The product tests cover real four-model inference, HOLD, CSV exports and reference integrity. The original charter and development manifest SHA-256 digests matched, all 13,358 raw paths were present and no raw timestamps indicated modifications since the Phase 3 full hash verification. No raw files were rehashed during this phase. Legacy split tests checked manifest metadata. Reserved image contents stayed unopened.

The [traceability matrix](REQUIREMENTS_TRACEABILITY.md) preserves the original requirements and maps O1/O2, applicable FRs/NFRs, AC-1–AC-4, all six KPIs, five negative tests and the gates. The [baseline oracle protocol](BASELINE_EVALUATION_PROTOCOL.md) freezes the proposed Phase 6 reference and records blocked acceptance prerequisites. ResNet18 is the leading classifier, and frozen PatchCore is the proposed architectural comparator for Phase 6. Scope approval, stakeholder and local problem validation, an approved RGB mask protocol, critical-case definitions and acquisition-independent evidence remain pending. Phase 6 has not started.

```text
fabinspect-ai/
  .venv/
  ai_engine/{data,evaluation,inference,models,training}/
  checkpoints/
  configs/
  dataset/{raw,manifests}/
  documentation/
  results/{dataset_verification,evidence,graphs,metrics}/
  scripts/
  tests/
  app.py
  run_demo.bat
  .gitignore
  AGENTS.md
  README.md
  requirements.txt
```
