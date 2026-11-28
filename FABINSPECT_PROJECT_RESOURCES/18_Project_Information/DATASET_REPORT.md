# LangFabric dataset verification

Audit date 2026-11-26. The original source extract was audited before migration. See `../results/dataset_verification/summary.json` and `file_sha256.json` for measured evidence and file identities.

| Item | Measured |
|---|---:|
| Input JPEGs at 1024 × 1024 | 6,384 |
| Normal inputs | 5,794 |
| Defective inputs | 590 |
| PNG mask sidecars | 590 |
| Caption sidecars | 6,384 |
| Files hashed | 13,358 |
| Texture IDs | 16 (T1–T16) |
| Defect names in captions | 12 |
| Corrupted images or masks | 0 |
| Missing captions, missing required masks or orphan sidecars | 0 |
| Image/mask dimension mismatches | 0 |
| Exact image duplicate groups (SHA-256) | 0 |
| Existing train/test/validation directories or split manifest found | 0 |

All captions satisfied the verifier's basic schema and texture checks. Mask pairing used the same parent folder and sample stem. Every mask is nonconstant RGB and contains more than two distinct colours (6–256 in the audit). Equal dimensions and matching stems establish mechanical correspondence. The semantic foreground encoding and spatial alignment still require independent visual and label review. Do not assume a binary PNG or silently binarize. Agree the encoding, foreground definition and any threshold with the dataset custodian or guide, then version the decision and use controlled registration fixtures.

## Defect coding discrepancy

| Filename code | Caption category | Count |
|---|---|---:|
| D1 | loose weft | 15 |
| D2 | dirty | 45 |
| D2 | bad edge | 99 |
| D3 | scratch | 75 |
| D4 | knot yarn | 64 |
| D5 | broken warp | 30 |
| D6 | wrong draw | 24 |
| D7 | oil stain | 3 |
| D8 | line | 63 |
| D9 | backfold | 60 |
| D10 | repair mark | 42 |
| D11 | warp direction defect | 10 |
| D12 | dirty | 60 |

D2 is ambiguous locally and dirty spans D2/D12. The paper's codebook also differs from several observed pairs. Preserve original fields and reconcile the vocabulary with authoritative version-specific evidence before supervised classification. The verifier's empty issue dictionary reflects structural checks. Annotation semantics require separate review.

## Provenance and licence

Ni et al.'s [Scientific Data paper](https://www.nature.com/articles/s41597-026-08651-9_reference.pdf) describes the dataset and identifies the [Figshare deposit](https://doi.org/10.6084/m9.figshare.31878400). Its Usage Notes identify the **dataset** as [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The authors' [project repository](https://github.com/yoyoulllll5/LangFabric) points to the same deposit. Retain attribution, the licence link and a record of changes when redistributing derivatives. The extract contains no licence or archive manifest. The versioned Figshare metadata endpoint was unavailable during this run, so local release identity and canonical checksum remain open.

## Leakage assessment

Captions, filename codes and folder paths encode outcomes. Keep those fields out of image-only model features and inference inputs. Exact hashes cannot detect re-encodes, adjacent crops or visually similar repeated captures. Recover roll, batch, capture session, device or site lineage and independently review perceptual duplicate clusters before any split. Freeze the independent partition and keep labels sealed. See ACCEPTANCE_PLAN.md. Oil stain has only three captions, so precision of slice estimates and representativeness must be reviewed before acceptance.

## Follow-up evidence

See ANNOTATION_FOLLOWUP.md for paper and author repository differences, the five sampled RGB PNG intensity histograms, and the unknown intermediate-value rule. The published paper documents cross-texture experiments even though this local extract has no physical split files. The checksum recheck compared all 13,358 source files against the original audit with zero missing, extra or changed paths. The current copy under `dataset/raw` matched the same inventory. See [destination checksum evidence](../results/evidence/local-checksums.json).


## Phase 13 manifest verification

The frozen manifests retain 4,491 training, 955 development validation and 938 sealed held-out rows. Their SHA-256 digests matched Phase 3, and recorded sample IDs, image hashes and related groups had zero cross-partition overlap. Phase 13 accessed only held-out manifest metadata. The validation partition contains 873 normal and 82 defective rows. The 64 eligible defect type targets use Phase 9 provisional caption and code rules, including Dirty D12 only. The [configuration and data evidence](PHASE_13_ENGINEERING.md) records the sensitivity limits and the unresolved mask protocol.
