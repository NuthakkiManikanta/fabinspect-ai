# Phase 3 exploratory supervised baselines

2026-11-27. Both binary baselines were trained and verified for exploratory prototype development. CP1 Gate 1 remains pending.

## Environment and model architectures

The existing Windows x64 environment uses Python 3.13.0 and pip 24.2. Pillow 11.3.0, torch 2.11.0+cpu, torchvision 0.26.0+cpu, numpy 2.5.5, pandas 3.1.1, scikit-learn 1.9.1, matplotlib 3.11.2. CPU tensor execution, package imports and pip check passed. CUDA is unavailable.

The custom CNN has 16, 32 and 64 output channels across three convolution blocks with batch normalisation, ReLU and max pooling. Adaptive 2 × 2 average pooling feeds dropout and a 256-to-1 classifier. It has 24,721 parameters, all trainable.

ResNet18 has a frozen ImageNet backbone and 512-to-1 supervised head, with 513 trainable parameters of 11,177,025 total. Frozen batch-normalisation layers stayed in evaluation mode. Its official IMAGENET1K_V1 weight file verified as SHA-256 `f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec`. Optional last-block fine-tuning exists and was disabled in this run. [Official weights documentation](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.resnet18.html)

## Training and selection

Each run used 4,491 fixed training and 955 fixed validation images, RGB at 224 × 224, ImageNet normalisation, seed 42, batch size 16, six Torch threads, zero loader workers, AdamW and weighted BCEWithLogitsLoss. The training-only positive loss weight was 9.7440. Learning rates were 0.001 for CNN and 0.003 for ResNet18. CNN used horizontal flip and brightness augmentation. ResNet18 reused in-memory deterministic frozen features across epochs, so no stochastic image augmentation was applied for that model. Both used the full uncropped resized image.

Initial one-epoch smoke runs used 32 training and 32 validation images for each model. The first full CNN batch took 0.46 s and projected about 128 s for training batches in one epoch. The first full ResNet18 feature batch took about 1.0 s and projected about 270 s for training feature extraction. Actual end-to-end times below include validation and, for ResNet18, feature extraction.

| Model | Epochs | Best epoch by validation AUROC | Training time (min) | Threshold | Best checkpoint size |
|---|---:|---:|---:|---:|---:|
| cnn | 3 | 3 | 7.06 | 0.049414 | 108,481 B |
| resnet18 | 3 | 3 | 5.24 | 0.325320 | 44,790,027 B |

Checkpoint selection used highest validation AUROC, with early-stop patience 2. Thresholds maximise validation balanced accuracy over observed scores, with ties favouring proximity to 0.5. The epoch table uses threshold 0.5. The validation comparison uses each saved threshold. Probabilities are sigmoid scores without a separate calibration fit.

| Model | Epoch | Train loss | Train acc. | Val. loss | Val. acc. | Precision | Recall | F1 | AUROC | Seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cnn | 1 | 1.1801 | 0.6150 | 1.0369 | 0.9099 | 0.4706 | 0.3902 | 0.4267 | 0.7319 | 145.4 |
| cnn | 2 | 1.0099 | 0.7250 | 0.9215 | 0.9016 | 0.4348 | 0.4878 | 0.4598 | 0.8426 | 148.7 |
| cnn | 3 | 0.8810 | 0.7753 | 1.6732 | 0.9393 | 0.9615 | 0.3049 | 0.4630 | 0.8670 | 129.1 |
| resnet18 | 1 | 0.7740 | 0.8764 | 0.5680 | 0.9330 | 0.5804 | 0.7927 | 0.6701 | 0.9434 | 0.7 |
| resnet18 | 2 | 0.5472 | 0.9372 | 0.4611 | 0.9131 | 0.4966 | 0.9024 | 0.6407 | 0.9773 | 0.7 |
| resnet18 | 3 | 0.4598 | 0.9472 | 0.3794 | 0.9592 | 0.7216 | 0.8537 | 0.7821 | 0.9841 | 0.7 |

## Validation results

| Metric | Always normal | CNN | ResNet18 |
|---|---:|---:|---:|
| Accuracy | 0.9141 | 0.7906 | 0.9110 |
| Balanced accuracy | 0.5000 | 0.7639 | 0.9347 |
| Precision | 0.0000 | 0.2521 | 0.4907 |
| Recall | 0.0000 | 0.7317 | 0.9634 |
| F1 | 0.0000 | 0.3750 | 0.6502 |
| Specificity | 1.0000 | 0.7961 | 0.9061 |
| AUROC | 0.5000 | 0.8670 | 0.9841 |
| Average precision | 0.0859 | 0.6152 | 0.9080 |
| False positive rate | 0.0000 | 0.2039 | 0.0939 |
| False negative rate | 1.0000 | 0.2683 | 0.0366 |
| ECE (10 bins) | 0.0859 | 0.0310 | 0.1164 |
| Confusion matrix (rows actual) | [[873, 0], [82, 0]] | [[695, 178], [22, 60]] | [[791, 82], [3, 79]] |

The fixed held-out partition remained reserved. These development validation metrics cannot establish formal KPI compliance or independent acceptance. The underlying histories and per-sample validation scores are in [results/metrics/phase3](../results/metrics/phase3).

## Checkpoints, inference and visualisations

The verified best checkpoints are `checkpoints/cnn_best.pth` and `checkpoints/resnet18_best.pth`. The latest checkpoints retain optimiser, RNG and epoch state for resume. The best files contain preprocessing, label mapping, decision threshold, training configuration, validation metrics and manifest hashes.

| Model | Validation image | Actual | Predicted | P(defective) | Inference (ms) |
|---|---|---|---|---:|---:|
| cnn | T1-D0-005 | normal | normal | 0.0193 | 31.8 |
| cnn | T1-D2-008 | defective | defective | 0.1314 | 24.3 |
| cnn | T1-D0-161 | normal | defective | 0.0767 | 25.1 |
| cnn | T1-D12-032 | defective | normal | 0.0151 | 26.5 |
| resnet18 | T1-D0-005 | normal | normal | 0.0628 | 74.3 |
| resnet18 | T1-D12-032 | defective | defective | 0.3527 | 75.0 |
| resnet18 | T1-D0-135 | normal | defective | 0.4258 | 76.0 |
| resnet18 | T2-D12-005 | defective | normal | 0.2702 | 77.2 |

The [graphs](../results/graphs) include accuracy and loss histories, confusion matrices, ROC and precision–recall curves, metric and duration comparisons, and real validation examples.

## Verification and next gate

Ran 20 tests in 55.593s. All Phase 1 and Phase 2 tests passed again. Both trained checkpoints load and predict. The [integrity check](../results/evidence/phase3-checksums.json) matched all 13,358 raw files and the original charter. [Test log](../results/evidence/phase3-tests.txt)

These models perform image-level binary classification. D2 label reconciliation and a mask interpretation protocol are still open. The scope approvals for LangFabric, fabric-only inspection and software-only local inference, local problem validation and named stakeholder ownership remain pending. Phase 4 requires separate authorisation. Its formal capstone work also depends on applicable university approvals. The prototype has a verified classifier and CLI, with later phases still needed for the complete system.

```text
fabinspect-ai/
  .venv/
  ai_engine/{data,models,training,evaluation,inference}/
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
