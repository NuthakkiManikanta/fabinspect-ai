# Phase 2 exploratory dataset preparation

2026-11-27. CP1 Gate 1 remains pending. This work prepares a binary-classification prototype under exploratory authorisation. Formal capstone implementation still requires problem validation and the university approvals listed below.

## Dataset analysis and partitions

The audited dataset contains 6,384 JPEGs at 1024 × 1024 across 16 textures. There are 5,794 normal and 590 defective samples, a 9.82:1 class ratio. The 590 original masks and 6,384 captions were preserved. There are 12 distinct caption-reported defect names across 13 code/name combinations. For 64 × 64 luminance thumbnails, the mean intensity and average within-image standard deviation were 160.55 and 14.62 for normal images and 157.71 and 24.14 for defective images. These are descriptive dataset statistics.

| Partition | Total | Normal | Defective | Share |
|---|---:|---:|---:|---:|
| Train | 4,491 | 4,073 | 418 | 70.35% |
| Validation | 955 | 873 | 82 | 14.96% |
| Held-out test | 938 | 848 | 90 | 14.69% |

All 16 textures appear in each split. Validation has zero defects for T4, T8, T11 and T13, and test has zero for T4. The [summary](../results/metrics/phase2_summary.json) holds the full texture-by-class counts, reported defect names by texture, luminance and partition statistics. The [PNG outputs](../results/graphs) cover class counts, texture counts, caption-reported defects, the defect-by-texture matrix and training examples with unthresholded original masks. The [manifests](../dataset/manifests) contain the full dataset, each partition and a 4,073-image normal-only reference subset.

## Leakage controls and limitations

The scan found zero exact duplicate image groups and 8,908 visually similar pair links in 234 multi-sample groups. The conservative rule groups whole-image previews with Hamming distance at most 4 on 64-bit dHash and mean absolute RGB thumbnail error at most 3/255. The largest component contains 218 images. Repetitive texture can yield false positives, and two groups span binary labels. Folder labels were preserved and each group was kept together. The aligned overlap check found zero pairs sharing two distinct informative luminance tiles. Translated or recompressed crops can escape the exact tile screen. [Pair evidence](../results/metrics/phase2_related_pairs.json)

Connected groups were allocated with seed 42 toward 70/15/15 while minimising deviations by binary label and texture. Tests found zero sample overlap, duplicate SHA-256 leakage or related-group crossings. The split was fixed before model development and existing manifests reject assignment changes. Reserve test data for final exploratory comparisons. Use validation for model choices, thresholds and calibration. Unknown roll, frame, device, site and capture-session lineage prevents an AC-3 independence claim. The authors describe inline acquisition and texture-based benchmark evaluations. The filename suffix is a sample index, so source-group IDs remain blank. [Authors' repository](https://github.com/yoyoulllll5/LangFabric)

## Preprocessing and environment

The CPU pipeline reads RGB images on demand, resizes bilinearly to configurable dimensions with a 224 × 224 default, applies fixed channel normalisation and returns contiguous float32 NCHW batches with 0 for normal and 1 for defective. Validation and inference are deterministic. Optional seeded horizontal flips and brightness jitter apply only to supervised training. Loss weights calculated from training rows are 0.5513 for normal and 5.3720 for defective. Use class-weighted loss with uniform sampling by default to avoid combining two class-balancing adjustments. Weighted training sampling is available as an alternative. Validation and test retain their observed distributions. Use deterministic normal-only inputs for anomaly references.

The existing isolated Python 3.13.0 environment uses Pillow 11.3.0 and pip 24.2. Pillow and the Phase 2 modules import successfully and pip check passed. requirements.txt retains the actual runtime dependency, Pillow. Package metadata confirms Windows x64 Python 3.13 availability for a matching PyTorch 2.11 and torchvision 0.26 CPU pair, NumPy, pandas, scikit-learn and Matplotlib. OpenCV publishes a Windows x64 stable-ABI CPU wheel. The optional stack remains uninstalled and its full dependency resolution and runtime checks are pending for model work. [PyTorch CPU wheels](https://download.pytorch.org/whl/cpu/torch/) · [Torchvision compatibility matrix](https://github.com/pytorch/vision#installation) · [NumPy](https://pypi.org/project/numpy/#files) · [pandas](https://pypi.org/project/pandas/#files) · [scikit-learn](https://pypi.org/project/scikit-learn/#files) · [Matplotlib](https://pypi.org/project/matplotlib/#files) · [OpenCV](https://pypi.org/project/opencv-python/#files)

## Verification and approval

The [test log](../results/evidence/phase2-tests.txt) records 14 passing automated tests, including all five Phase 1 tests. The [checksum check](../results/evidence/phase2-checksums.json) matched all 13,358 raw files and the original charter.

The first test run hit a Windows access error when Python created temporary fixture directories. The tests now use individual files in the writable test directory and clean them up. Windows denied removal of the two directories from that first run. They are outside the dataset and do not affect verification.

The D2 code conflict and RGB mask interpretation remain unresolved. The authors describe PNG masks and the prior paper review records expert-reviewed LabelMe annotations. The published workflow reviewed here supplies no confirmed rule for intermediate mask intensities. Multiclass truth and formal pixel scoring remain blocked where affected. Original sidecars were retained. [Annotation follow-up](ANNOTATION_FOLLOWUP.md) · [Dataset paper](https://doi.org/10.1038/s41597-026-08651-9)

The data pipeline is ready for authorised exploratory Phase 3 work after CPU model dependencies are installed. Formal work still requires CP1 Gate 1, including versioned local reproduction or signed named stakeholder validation, confirmation of the deployment owner, and approval for LangFabric, fabric-only inspection and software-only inference. No models were trained and Phase 3 has not started.

```text
fabinspect-ai/
  .venv/
  ai_engine/data/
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
