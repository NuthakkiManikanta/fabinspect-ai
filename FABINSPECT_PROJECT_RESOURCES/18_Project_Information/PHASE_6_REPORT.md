# Phase 6 exploratory Enhanced PatchCore

## Result

The selected variant was **A2_GABOR**, with frozen ResNet18 layer2/layer3 features at 28 × 28, 96 seeded deep channels, eight Gabor responses and a 768 × 104 bank. Its raw max-patch threshold is 1.407872. The final normal-only fit used 4,073 images and took 175.5 s. The reusable artifact is 11.59 MB and has SHA-256 `0fa3f24b2082800c48c038afaee8d9097d0dbb1e9fa5771a074aca6030272d79`.

**RQ1** The higher-resolution pilot scored lower than A0 on tuning, and removing layer1 and the 56-grid improved the all-component variant. **RQ2** Gabor alone improved the compact tuning comparison. LBP and combined texture settings did not. **RQ3** Reflection yielded different operating trade-offs and was not selected. **RQ4** The compact bank reduced bank storage. Runtime and quality effects are measured below. **RQ5** A separate calibrated score could be fit and measured under the recorded sample support.

[Architecture and pseudocode](ENHANCED_PATCHCORE_ARCHITECTURE.md) · [Full ablation results](ABLATION_STUDY.md)

## Matched five-model development evaluation

The separate evaluation subset contains 247 images, including 24 defects. All five models were scored on those same IDs. Timing uses 30 matched batch-one CPU inputs per model, three warm-ups and six Torch threads. It includes decode, preprocessing and decision. Loading and optional heatmap rendering are measured separately or excluded. Sampled working set is process-wide and is not isolated model memory.

| Model | AUROC (grouped 95% CI) | AP | Accuracy | Balanced acc. | Precision | Recall | F1 | Specificity | FPR/FNR | TN/FP/FN/TP | p95 ms | RSS MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| Custom CNN | 0.871 (0.789–0.935) | 0.652 | 0.834 | 0.778 | 0.333 | 0.708 | 0.453 | 0.848 | 0.152/0.292 | 189/34/7/17 | 16.17 | 438.9 |
| ResNet18 | 0.978 (0.952–0.995) | 0.887 | 0.895 | 0.923 | 0.479 | 0.958 | 0.639 | 0.888 | 0.112/0.042 | 198/25/1/23 | 43.28 | 542.8 |
| PatchCore | 0.891 (0.803–0.959) | 0.716 | 0.899 | 0.832 | 0.486 | 0.750 | 0.590 | 0.915 | 0.085/0.250 | 204/19/6/18 | 43.21 | 556.2 |
| PaDiM | 0.865 (0.772–0.944) | 0.625 | 0.810 | 0.802 | 0.311 | 0.792 | 0.447 | 0.812 | 0.188/0.208 | 181/42/5/19 | 42.26 | 559.2 |
| Enhanced PatchCore | 0.862 (0.745–0.958) | 0.745 | 0.826 | 0.792 | 0.327 | 0.750 | 0.456 | 0.834 | 0.166/0.250 | 186/37/6/18 | 85.55 | 541.1 |

Enhanced minus frozen PatchCore AUROC is -0.029, paired 95% interval -0.097 to +0.025. This compares conditional scores on development groups using 1000 paired related-group resamples. The frozen thresholds stay fixed. Calibration and selection have separate roles. This development data shares the original corpus and lacks independent acquisition evidence.

## Tiny and border observations

Across all 955 validation diagnostics, Enhanced PatchCore detected 1/9 caption-reported tiny defects and frozen PatchCore detected 0/9. For caption edge/side records, Enhanced detected 46/59 and frozen PatchCore 43/59. These positions are textual proxies. RGB masks remain untouched, and no approved pixel locations or severity labels were inferred.

- PatchCore outer-band maxima occurred in 16/16 selected false positives and 16/16 texture-matched true negatives.
- Enhanced PatchCore outer-band maxima occurred in 6/6 selected false positives and 6/6 texture-matched true negatives.

The border comparison uses convenience-matched validation normal images. It cannot establish acquisition robustness or a causal border effect. Compare continuous responses and failures on the same image in the localisation exports.

## Calibration and KPI progress

Logistic calibration used 196 separate development rows with 18 defects. Evaluation Brier is 0.0489, ECE 0.0349, and the calibration-prevalence baseline Brier 0.0878. A separate logistic mapping on frozen PatchCore achieved Brier 0.0478 and ECE 0.0240. The probability has no manufacturing calibration claim. The model decision continues to use the raw anomaly threshold.

| KPI | Status | Evidence |
|---|---|---|
| KPI-1 | Exploratory target not achieved | AUROC 0.862, paired score difference -0.029. Formal acceptance pending. |
| KPI-2 | Blocked | Approved RGB mask interpretation and pixel protocol pending. |
| KPI-3 | Exploratory target not achieved | p95 85.55 ms, fixed cap 33.76 ms. Quality check uses paired AUROC, recall and tiny-subgroup detections without regression. |
| KPI-4 | Blocked | Approved critical defects and operating conditions pending. |
| KPI-5 | Blocked | Independent condition lineage and agreed condition-gap contract pending. |
| KPI-6 | Exploratory target not achieved | ECE 0.035 vs separately calibrated frozen reference 0.024; formal acceptance pending. |

## Application and verification

The six-page app retains its baseline workflows and adds Enhanced PatchCore for single-image and batch inspection, optional comparison overlays, a five-model evaluation, ablation charts and KPI status. ResNet18 remains the default. Open [localhost:8501](http://localhost:8501) or run `run_demo.bat`. [Demo guide](DEMO_USER_GUIDE.md)

The restarted app returned health status ok. A live browser inspection of validation sample T1-D0-005 returned PASS with ResNet18, score 0.0628 at threshold 0.3253. Fresh and legacy registry import checks passed. Browser uploads and downloads were not tested.

Ran 43 tests in 31.909s. Pip check passed. The [integrity record](../results/evidence/phase6-integrity.json) verifies the original charter, four frozen artifact hashes and thresholds, and the manifest hashes. It compares 13,358 raw paths and metadata against prior full SHA-256 evidence. Phase 6 did not rehash raw images. Held-out image contents stayed unopened. The held-out manifest was checksummed as opaque bytes for integrity.

[Research metrics and raw timing trials](../results/metrics/phase6) · [13 figures](../results/graphs) · [Original-size maps and overlays](../results/graphs/phase6_examples) · [Test log](../results/evidence/phase6-tests.txt)

## Readiness

The fitted model and five-model inference path can be integrated in a separately authorised Phase 7. No backend or frontend was started. CP1 Gates 1 and 2, formal O3 approval, local problem and stakeholder validation, scope changes, approved RGB masks, critical conditions and independent evidence remain pending. No formal segmentation metrics or compliance claims were made.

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
