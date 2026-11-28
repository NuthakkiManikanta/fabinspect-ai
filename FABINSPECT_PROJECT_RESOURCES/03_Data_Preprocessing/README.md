# Preprocessing and split evidence

The shared audit reads RGB images and records dimensions, hashes, sidecar paths and grouped splits. Bounded out-of-range geometry is surfaced by validation. Related captures and duplicates were grouped before splitting. See the editable and rendered preprocessing flow and Phase 2 audit.

- Custom CNN uses fixed 224×224 RGB inputs, ImageNet channel normalisation, and configured training-only horizontal flip and brightness jitter. Weighted BCE compensates for fewer defective examples.
- Binary ResNet18 uses the same channel normalisation and 224×224 RGB inputs. The saved training run disabled augmentation and cached frozen ImageNet features. Weighted BCE was applied.
- PatchCore, PaDiM and Enhanced PatchCore preserve aspect ratio by letterboxing to 224×224 in inference. They use the saved mean and standard deviation and normal-only references. The enhanced route adds saved texture processing.
- Multiclass ResNet18 uses torchvision v2 resize and ImageNet channel normalisation. Its training script extracts frozen features and uses class-weighted cross-entropy for the linear head. The training run includes one unaugmented and one brightness/contrast-jittered embedding per source image. The validation pass is unaugmented.

The example shows validation sample T1-D12-032 before and after the actual deterministic multiclass resize. The original source is in the gallery. The RGB preview reverses normalisation for display. The NPY stores the exact float32 CHW input.
