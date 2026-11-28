# Trained model asset register

The six production and research artifacts stay in the original project. SHA-256 digests and the stored threshold values were checked against the Phase 13 freeze. The version for each binary detector is its artifact SHA-256. The multiclass checkpoint also carries an explicit policy version. All models have 224×224 RGB inputs after their own preprocessing.

## Custom CNN

Supervised weighted BCE, scratch weights and train-only augmentation.

- Checkpoint — [cnn_best.pth](../../checkpoints/cnn_best.pth) (108,481 bytes)
- SHA-256 — `5d0f494a360dd5ba3cac30588f81e4f7c3ad84bc3afd32aef7af169d09f6f4bf`
- Runtime version — `5d0f494a360dd5ba3cac30588f81e4f7c3ad84bc3afd32aef7af169d09f6f4bf`
- Saved threshold — `0.04941413551568985`
- Output — One logit, sigmoid score and binary decision.
- Weight provenance — No pretrained weights.
- [Fit record and configuration](../06_Training_Logs/phase3/cnn.json) · [Implementation](../12_Implementation_Code/source/ai_engine/models/supervised.py)

## Binary ResNet18

Weighted BCE on a binary head with cached frozen ResNet18 features.

- Checkpoint — [resnet18_best.pth](../../checkpoints/resnet18_best.pth) (44,790,027 bytes)
- SHA-256 — `e6782e3d08d3805579a7a885749e66967a8f2932d3ed270a7cbdcc5640a0c6b5`
- Runtime version — `e6782e3d08d3805579a7a885749e66967a8f2932d3ed270a7cbdcc5640a0c6b5`
- Saved threshold — `0.32531997561454773`
- Output — One logit, sigmoid score and binary decision.
- Weight provenance — torchvision ResNet18 ImageNet1K V1.
- [Fit record and configuration](../06_Training_Logs/phase3/resnet18.json) · [Implementation](../12_Implementation_Code/source/ai_engine/models/supervised.py)

## Standard PatchCore

Normal-only ResNet18 spatial embedding bank with seeded coreset.

- Checkpoint — [patchcore_baseline.pth](../../checkpoints/patchcore_baseline.pth) (14,685,261 bytes)
- SHA-256 — `3bc3d640a6b9a8679995c5175c22d805473939cc2e89e551558322b5c24e5333`
- Runtime version — `3bc3d640a6b9a8679995c5175c22d805473939cc2e89e551558322b5c24e5333`
- Saved threshold — `2.28940486907959`
- Output — Raw anomaly score, decision and optional map.
- Weight provenance — torchvision ResNet18 ImageNet1K V1.
- [Fit record and configuration](../06_Training_Logs/phase4/patchcore.json) · [Implementation](../12_Implementation_Code/source/ai_engine/models/anomaly.py)

## PaDiM

Normal-only per-location Gaussian fit with regularised covariance.

- Checkpoint — [padim_baseline.pth](../../checkpoints/padim_baseline.pth) (40,766,081 bytes)
- SHA-256 — `68b553764413a9b725ce9c775fca8765bc6c5909779ac256d27cd3decc32414d`
- Runtime version — `68b553764413a9b725ce9c775fca8765bc6c5909779ac256d27cd3decc32414d`
- Saved threshold — `8.600720882415771`
- Output — Raw Mahalanobis anomaly score, decision and optional map.
- Weight provenance — torchvision ResNet18 ImageNet1K V1.
- [Fit record and configuration](../06_Training_Logs/phase4/padim.json) · [Implementation](../12_Implementation_Code/source/ai_engine/models/anomaly.py)

## Enhanced PatchCore

Normal-only A2_GABOR candidate with bounded multiscale features and Gabor descriptors.

- Checkpoint — [enhanced_patchcore.pth](../../checkpoints/enhanced_patchcore.pth) (11,589,805 bytes)
- SHA-256 — `0fa3f24b2082800c48c038afaee8d9097d0dbb1e9fa5771a074aca6030272d79`
- Runtime version — `0fa3f24b2082800c48c038afaee8d9097d0dbb1e9fa5771a074aca6030272d79`
- Saved threshold — `1.4078719019889832`
- Output — Raw anomaly decision score, separate calibrated probability where available and optional map.
- Weight provenance — torchvision ResNet18 ImageNet1K V1.
- [Fit record and configuration](../06_Training_Logs/phase6/research.json) · [Implementation](../12_Implementation_Code/source/ai_engine/models/enhanced.py)

## Multiclass ResNet18

Frozen ImageNet embedding with weighted eight-logit linear head using provisional caption targets.

- Checkpoint — [resnet18_defect_type_best.pth](../../checkpoints/resnet18_defect_type_best.pth) (44,799,755 bytes)
- SHA-256 — `cfa6817801afb7383176a4c1a22489f31159b13c7fd54eb2b49874d135c13490`
- Runtime version — `phase9-provisional-v1`
- Saved threshold — `0.9719939231872559`
- Output — Eight uncalibrated scores with Unknown below the saved threshold.
- Weight provenance — torchvision ResNet18 ImageNet1K V1.
- [Fit record and configuration](../06_Training_Logs/phase9-training.json) · [Implementation](../12_Implementation_Code/source/ai_engine/inference/defect_type.py)
