# Exploratory Phase 9 defect type classifier

## Scope and annotation evidence

The user approved eight local caption-derived labels as provisional targets. The original manifests and annotations remain frozen. None of these labels received independent expert verification. Normal and Unknown are outside the eight trained defect classes. The matched captions and representative image/mask review supported the local vocabulary for exploratory use. The published codebook and texture assignments still conflict with several labels, notably Wrong Draw and Broken Warp. D2 Dirty was excluded throughout. The original charter and CP1 gates remain authoritative.

| Provisional category | Local code and annotation evidence | Candidate train | Retained train | Validation | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| Bad Edge | D2 Bad Edge captions, sampled frayed edges | 72 | 46 | 12 | 1.00 | 1.00 | 1.00 |
| Scratch | D3 captions, sampled linear marks, published texture conflict | 53 | 24 | 11 | 1.00 | 1.00 | 1.00 |
| Knot Yarn | D4 captions, sampled local features and compatible published texture list | 48 | 36 | 9 | 1.00 | 1.00 | 1.00 |
| Broken Warp | D5 captions and longitudinal disruptions, disputed T16 label | 21 | 14 | 4 | 1.00 | 1.00 | 1.00 |
| Wrong Draw | D6 captions and linear weave disruption, disputed T15 label | 17 | 17 | 3 | 1.00 | 1.00 | 1.00 |
| Backfold | D9 captions and sampled edge bands, disputed T14 label | 42 | 33 | 9 | 1.00 | 1.00 | 1.00 |
| Repair Mark | D10 captions and local weave changes, compatible published texture assignment | 29 | 28 | 6 | 1.00 | 1.00 | 1.00 |
| Dirty | D12 local captions and sampled spots on T1/T2. Published D12 code is Cut. | 41 | 40 | 10 | 1.00 | 1.00 | 1.00 |
| **Total** | | **323** | **241** | **64** | | | |

## Related-image screen

The audit compared 2,554 same-texture or metadata-matched train–validation pairs using normalized high-pass cross-correlation on 128 px grayscale previews, with translation up to 32 px. It removed training-side related groups for metadata matches or similarity at least 0.82. Nine Backfold training images were removed. The initially flagged T14-D9-003 pairing with T14-D9-016 and T14-D9-017 scored 0.234 and 0.212. A different pair, T14-D9-013 and T14-D9-016, scored 0.933 and triggered an exclusion. In all, 82 training images were removed. The screen reduces detected overlap and is limited by texture metadata, scaling, motion and missing acquisition lineage. It does not establish independent capture. [Audit](../results/evidence/phase9-partition-audit.json)

## Training and evaluation

A frozen ImageNet-1K V1 ResNet18 and an eight-output linear head use 224 px RGB and ImageNet normalization. Training uses seed 42, four CPU threads, a fixed brightness/contrast-augmented view per training image, and square-root inverse-frequency training-only weights. The head uses AdamW and weighted cross-entropy. Checkpoint selection ranks validation macro F1 and then lowest validation loss, with early stopping after ten unimproved epochs. The run reached its 60-epoch cap. CPU extraction and fit took 40.20 s. Median and p95 local CPU image-bytes-to-prediction latency were 71.4 ms and 76.9 ms.

| Epoch | Train loss | Train accuracy | Validation loss | Validation accuracy | Macro F1 |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.42265 | 99.58% | 0.40538 | 96.88% | 95.49% |
| 60 (selected) | 0.00181 | 100% | 0.00297 | 100% | 100% |

At the selected epoch, balanced accuracy, macro precision and recall, and weighted F1 were 100% against the provisional captions. The confusion matrix is diagonal with counts 12, 11, 9, 4, 3, 9, 6, 10. Same validation data informed checkpoint and threshold selection. [All epochs and per-image results](../results/evidence/phase9-training.json) · [Learning curves](../results/graphs/phase9_training.png) · [Confusion matrix](../results/graphs/phase9_confusion.png) · [Diagnostics](../results/graphs/phase9_diagnostics.png)

| Diagnostic | Accuracy | Macro F1 |
|---|---:|---:|
| Full images | 100% | 100% |
| Texture-only majority per texture, fitted on train | 85.94% | 82.22% |
| Overall majority class (Bad Edge) | 18.75% | 3.95% |
| Mask-guided crop, diagnostic only | 50.00% | 38.70% |
| Sensitivity with Wrong Draw and Broken Warp labels hypothetically swapped | 89.06% | 75.00% |

The crop diagnostic used the bounding box of first-channel mask intensities at least 240 with 64 px context. Mask semantics remain unresolved. Crops change scale and context, so the performance drop cannot isolate the texture contribution. Five categories occur in only one fabric texture. The validation results do not establish cross-texture generalisation. Prioritise adjudicated labels and independent roll/capture groups across textures before operational use.

## Manual review and local interface

The threshold 0.971993923 uses the highest development-validation coverage with at least 12 eligible predictions and 80% observed agreement. It accepted 64 of 64, all matching provisional labels. Scores are uncalibrated softmax values. A score below threshold returns **Unknown defect type — Manual review required.** Six of nine same-texture normal diagnostics exceeded the threshold and were assigned a defect type. This diagnostic does not measure defect detection or reliable unseen-class recognition. [Normal-image diagnostic](../results/evidence/phase9-normal-diagnostic.json)

The authenticated React route uses the standalone FastAPI /api/v1/defect-types endpoint with an image-only multipart input. It displays experimental status, score interpretation, category, timing and supported labels. Existing inspection decisions and model thresholds remain separate. The demo CSV includes the first available and lowest-scoring available examples per category where these differ. All validation top-1 predictions matched their provisional captions, so there were no validation top-1 errors to include. Normal diagnostics are included separately. [Demo prediction CSV](../DEMO_IMAGES/predictions.csv) · [Browser predictions](../results/evidence/phase9-browser-predictions.json)

## Model asset register

The five original entries retain their existing identities, digests and thresholds. The new entry is **Multiclass ResNet18**, version **phase9-provisional-v1**, at `checkpoints/resnet18_defect_type_best.pth`. It stores the class mapping, preprocessing, ImageNet fingerprint, weights and exploratory review threshold. [Six checkpoint identities](../results/evidence/phase9-integrity.json) · [API contract](../results/evidence/phase9-openapi.json)

Formal annotation validation, independent acceptance, CP1 Gates 1 and 2, and the combined detection/classification/localisation workflow remain pending. Phase 10 requires separate authorisation.

## Verification scope

The new model, experimental predictions and demo copies used train and validation records only. Existing partition regressions read held-out manifest metadata, and the integrity check hashed the held-out manifest. No held-out image, caption or mask contents were opened or used for training, tuning, evaluation or the demo.

The local React and FastAPI processes were restarted. The new route returned HTTP 401 without a session through the React proxy. Signed-in browser runs used an isolated verification database. [New browser checks](../results/evidence/phase9-browser-tests-final.txt) · [Original five-model browser regression](../results/evidence/phase9-browser-regression.txt) · [Python regression](../results/evidence/phase9-python-tests.txt) · [Frontend unit tests](../results/evidence/phase9-vitest.txt) · [Build](../results/evidence/phase9-build.txt)
