# Phase 4 exploratory anomaly detection baselines

2026-11-27. Both CPU references were fitted and verified. CP1 Gate 1 remains pending.

## Reference fitting

Both models used all 4,073 fixed normal training images and the same 955 validation images, including 82 defects. The reference CSV exactly matches the normal rows in the fixed training CSV. The development workloads shared deterministic 224 × 224 RGB preprocessing and one frozen ResNet18 feature stream per batch. Seed 42, batch size 16, six CPU threads and zero loader workers were used. The verified official ImageNet weight SHA-256 was `f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec`. Python 3.13.0, PyTorch 2.11.0+cpu and torchvision 0.26.0+cpu were reused. Pip check passed with the existing dependency set.

**PatchCore.** Layer2 and layer3 use 3 × 3 local average pooling. Bilinear alignment to 28 × 28 creates 384-dimensional patch vectors. The initial pool contains up to eight seeded uniform patches per image. Projected farthest-first selection (32 dimensions) condenses 32,584 candidates to 2,048 original-space vectors. Exact Euclidean one-nearest-neighbour search in 512-query and 2,048-bank chunks gives raw spatial scores. The maximum raw patch distance is the image score. This CPU adaptation uses ResNet18 instead of the paper's WideResNet50 configuration and uses a sampled candidate pool, direct concatenation and max distance rather than the published neighbourhood reweighting. [Roth et al., CVPR 2022](https://openaccess.thecvf.com/content/CVPR2022/html/Roth_Towards_Total_Recall_in_Industrial_Anomaly_Detection_CVPR_2022_paper.html) · [Authors' code](https://github.com/amazon-science/patchcore-inspection)

**PaDiM.** Layers 1–3 are nearest-neighbour aligned to 56 × 56. Forty-eight seeded channel selections from 448 inputs keep the CPU covariance workload bounded compared with the published 100-channel ResNet18 configuration. Streaming centred moments produce a separate empirical mean and covariance at each location. Covariances receive a 0.01 diagonal regulariser and are stored as Cholesky factors. Batched triangular solves yield Mahalanobis distances. The image score is the maximum after a one-cell Gaussian blur on the native grid. The fixed grid, dimensionality and coarse-grid smoothing are implementation settings for this CPU baseline. [Defard et al., PaDiM](https://arxiv.org/abs/2011.08785)

The paired 16-reference and 16-validation smoke test completed before full fitting. The full first reference batch took 0.51 s. First scoring batches took 0.160 s for PatchCore and 0.026 s for PaDiM, excluding shared feature extraction. The joint fit took 187.8 s and shared feature preparation took 173.1 s. Per-model totals below allocate that common cost to each model.

| Model | Reference images | Fitting time | Artifact size | Raw threshold |
|---|---:|---:|---:|---:|
| PatchCore | 4,073 | 179.5 s | 14,685,261 B | 2.289405 |
| PaDiM | 4,073 | 181.3 s | 40,766,081 B | 8.600721 |

## Validation comparison

The anomaly models maximise validation balanced accuracy. Ties favour the higher threshold, which is placed between neighbouring scores when possible. The artifacts freeze these raw-score thresholds. No probability calibration was fitted for anomaly scores. Phase 3 classifier metrics use their existing validation thresholds. All four models were compared on the same validation IDs.

| Metric | PatchCore | PaDiM | CNN | ResNet18 |
|---|---:|---:|---:|---:|---:|
| AUROC | 0.8710 | 0.8545 | 0.8670 | 0.9841 |
| Average precision | 0.6446 | 0.5878 | 0.6152 | 0.9080 |
| Accuracy | 0.9005 | 0.8220 | 0.7906 | 0.9110 |
| Balanced accuracy | 0.8075 | 0.7921 | 0.7639 | 0.9347 |
| Precision | 0.4488 | 0.2925 | 0.2521 | 0.4907 |
| Recall | 0.6951 | 0.7561 | 0.7317 | 0.9634 |
| F1 | 0.5455 | 0.4218 | 0.3750 | 0.6502 |
| Specificity | 0.9198 | 0.8282 | 0.7961 | 0.9061 |
| False positive rate | 0.0802 | 0.1718 | 0.2039 | 0.0939 |
| False negative rate | 0.3049 | 0.2439 | 0.2683 | 0.0366 |
| Confusion matrix (actual rows) | [[803, 70], [25, 57]] | [[723, 150], [20, 62]] | [[695, 178], [22, 60]] | [[791, 82], [3, 79]] |

## Preliminary CPU latency

Thirty shared validation inputs (15 normal and 15 defective) were timed per model after three warm-ups. Timings include file decode, preprocessing and scoring. Checkpoint loading and decorative heatmap rendering are outside the timed path.

| Model | p50 ms | p95 ms | p99 ms |
|---|---:|---:|---:|
| patchcore | 47.5 | 52.0 | 52.4 |
| padim | 33.9 | 49.4 | 60.2 |
| cnn | 12.4 | 13.7 | 14.1 |
| resnet18 | 38.7 | 41.9 | 42.7 |

## Localisation and CLI

The four-model prediction CLI reloads either anomaly artifact without refitting. Each model uses the same fixed display scale for all its examples, based on the 99th percentile of validation image scores. Raw maps remain available independently of display scaling and smoothing. Non-square inputs are letterboxed and the map is bilinearly resized, cropped to remove padding and restored to original dimensions. The non-square geometry is tested, while score validity was measured on square LangFabric inputs. Optional boxes mark connected regions in the upper 2% of each rejected image's rendered response. This is a display heuristic and remains separate from the original mask annotations.

| Model | Validation image | Actual | Predicted | Raw score | Full inference incl. render (ms) |
|---|---|---|---|---:|---:|
| patchcore | T1-D0-007 | normal | normal | 2.2797 | 77.1 |
| patchcore | T1-D12-035 | defective | defective | 2.2897 | 81.7 |
| patchcore | T1-D0-005 | normal | defective | 2.4032 | 75.9 |
| patchcore | T1-D12-032 | defective | normal | 2.1201 | 69.6 |
| padim | T1-D0-058 | normal | normal | 8.1581 | 100.8 |
| padim | T1-D12-032 | defective | defective | 9.1115 | 137.2 |
| padim | T1-D0-005 | normal | defective | 11.6960 | 126.7 |
| padim | T10-D3-038 | defective | normal | 8.2041 | 110.9 |

The [graphs](../results/graphs) contain ten Phase 4 PNGs covering confusion matrices, ROC, precision–recall, score distributions, operating thresholds, both localisation montages, the four-model comparison and latency. The [metrics directory](../results/metrics/phase4) contains the full configuration, reference identifiers, validation predictions and raw latency observations. The [CLI examples](../results/graphs/phase4_examples) include original images, raw maps, heatmaps and overlays.

```powershell
& ./.venv/Scripts/python.exe -B scripts/fit_anomaly.py --smoke
& ./.venv/Scripts/python.exe -B scripts/fit_anomaly.py
& ./.venv/Scripts/python.exe -B scripts/render_phase4.py
& ./.venv/Scripts/python.exe -B scripts/predict_fabric.py checkpoints/patchcore_baseline.pth dataset/raw/LangFabric/LangFabric/normal/T1-D0-005.jpg --heatmap-dir results/graphs/phase4_examples/patchcore_normal
& ./.venv/Scripts/python.exe -B scripts/predict_fabric.py checkpoints/padim_baseline.pth dataset/raw/LangFabric/LangFabric/defect/T1-D12-032.jpg --heatmap-dir results/graphs/phase4_examples/padim_defective
```

No temporary Streamlit application or launch batch file was present. The CLI is the available demonstration.

Several exported maps show strong responses along image borders. For example, PatchCore rejected normal sample T1-D0-005 with regions along the border and missed defective sample T1-D12-032. This is an observed localisation and detection limitation for the baseline.

## Verification and readiness

Ran 27 tests in 22.164s. The original 20 tests passed along with the new anomaly tests. Analytic examples checked nearest-neighbour and Mahalanobis outputs. The artifact tests exercised loading without fitting and original-dimension images and overlays. [Test log](../results/evidence/phase4-tests.txt)

Phase 4 fitting, scoring, rendering and CLI examples used only development images. Legacy partition tests opened manifest metadata to verify split structure. The charter and development manifests matched their prior SHA-256 checksums. All 13,358 original paths matched the Phase 3 inventory and file metadata showed no changes since that full SHA-256 check. Raw bytes were not rehashed in Phase 4 to avoid opening reserved image contents. [Integrity evidence](../results/evidence/phase4-integrity.json)

These LangFabric CPU references are ready for separately authorised exploratory Phase 5 integration and comparison. Phase 5 has not started. The unresolved RGB mask protocol blocks formal pixel AUROC, IoU and Dice. Unverified acquisition lineage prevents claiming AC-3 independence. CP1 Gate 1, LangFabric and software-only scope approvals, local problem validation and named stakeholder confirmation remain pending.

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
  .gitignore
  AGENTS.md
  README.md
  requirements.txt
```
