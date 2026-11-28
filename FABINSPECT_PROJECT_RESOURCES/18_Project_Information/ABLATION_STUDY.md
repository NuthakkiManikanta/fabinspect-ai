# Phase 6 ablation study

## Predeclared design

Seed 42 assigned the original validation related groups to tuning, calibration and evaluation, targeting 50%, 22% and 28%. The exact memberships and original manifest hashes were recorded before pilot scoring. The pilot used 1,024 texture-stratified normal training images. A0 is the original frozen PatchCore artifact fitted on 4,073 and its original operating point. All new variants fit on identical pilot rows and used the same tuning inputs. Pilot thresholds maximise balanced accuracy.

Eligibility required recall within five percentage points of A0 and at least as many tuning tiny-defect detections. Rank eligible variants by AUROC, then AP, smaller bank and identifier. If none qualify, retain the highest-AUROC research result and disclose the fallback. The tiny guard inherits A0's zero detections, so meeting it alone gives limited assurance. Calibration and separate evaluation rows were excluded from selection.

| Role | Normal | Defective |
|---|---:|---:|
| tuning | 472 | 40 |
| calibration | 178 | 18 |
| evaluation | 223 | 24 |

## Pilot results

Joint pilot fit took 62.7 s. Pilot latency uses 30 aligned tuning images per configuration after warm-up. Pilot banks coexist in one process, so it is inappropriate to interpret process working sets as isolated model memory.

| Experiment | Components | Bank vectors × dim. | AUROC | AP | Balanced acc. | Recall | Tiny caught | Caption edge caught | p95 ms |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| A0 | Frozen reference | 2048 × 384 | 0.863 | 0.613 | 0.788 | 0.650 | 0/4 | 20/29 | 54.4 |
| A1 | Layer1–3, 56-grid, dense channels | 1024 × 448 | 0.842 | 0.568 | 0.786 | 0.725 | 0/4 | 20/29 | 128.8 |
| A2_LBP | Compact + LBP | 768 × 106 | 0.854 | 0.558 | 0.796 | 0.800 | 1/4 | 25/29 | 82.4 |
| A2_GABOR | Compact + Gabor | 768 × 104 | 0.873 | 0.627 | 0.811 | 0.675 | 0/4 | 20/29 | 108.6 |
| A2_BOTH | Compact + LBP and Gabor | 768 × 114 | 0.850 | 0.590 | 0.808 | 0.675 | 0/4 | 20/29 | 86.5 |
| A3 | Compact + reflection | 768 × 96 | 0.860 | 0.578 | 0.795 | 0.775 | 1/4 | 24/29 | 42.4 |
| A4 | Compact deep only, max | 768 × 96 | 0.856 | 0.558 | 0.806 | 0.800 | 1/4 | 24/29 | 77.6 |
| A4_TOP | Compact deep only, top mean | 768 × 96 | 0.870 | 0.623 | 0.812 | 0.675 | 0/4 | 20/29 | 62.6 |
| A5 | All components with top mean | 768 × 114 | 0.860 | 0.628 | 0.790 | 0.625 | 0/4 | 17/29 | 90.6 |
| A5_NO_TEXTURE | A5 without texture | 768 × 96 | 0.844 | 0.611 | 0.786 | 0.750 | 1/4 | 22/29 | 85.8 |
| A5_NO_BORDER | A5 without reflection | 768 × 114 | 0.844 | 0.616 | 0.789 | 0.675 | 0/4 | 19/29 | 53.0 |
| A5_NO_SCALE | A5 without layer1 and high spatial grid | 768 × 114 | 0.872 | 0.667 | 0.825 | 0.700 | 0/4 | 22/29 | 44.5 |

The rule selected **A2_GABOR**, with 11 eligible variants and fallback set to False. It was refitted using all 4,073 normal training images. The final threshold was then derived from tuning alone. [All raw pilot scores and configurations](../results/metrics/phase6)

At the compact grid, Gabor improved tuning AUROC relative to deep-only A4. Adding LBP alone or adding both descriptors did not improve A4 AUROC. The top-mean score improved A4 tuning AUROC but reduced its tiny detections. Removing layer1 and the 56-grid improved A5 tuning AUROC. This combination removal changes both grid size and included layer. These are exploratory ablations on a small development design, with some comparisons confounded by differing bank dimensions and source population sizes.

The normal-only refits do not establish causality or independent generalisation. Results on the 955-image diagnostic pool reuse the tuning groups. The separate evaluation subset is disjoint from selection and calibration within this study, although the larger validation pool has prior project exposure. Related groups are available but physical capture groups remain unverified.
