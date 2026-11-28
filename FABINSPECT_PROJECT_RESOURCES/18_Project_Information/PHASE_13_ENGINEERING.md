# Phase 13 engineering evaluation

The local exploratory extension reproduced the frozen six-model system on LangFabric development validation. The university charter and the completed ten-phase plan remain authoritative. Formal acceptance, independent performance, approved mask decoding and human sign-off remain open.

## Protocol, data and assets

[Protocol v1.0](PHASE_13_EVALUATION_PROTOCOL.md) was frozen before inference. The [configuration](../results/evidence/phase13-configuration.json) records exact preprocessing, source and protocol digests, package inventory, checkpoint SHA-256 values and thresholds. All six checkpoints and thresholds matched Phase 12. Binary classifiers use their saved classifier scores, anomaly detectors use the raw anomaly score for decisions, and provisional typing uses an uncalibrated softmax score for its abstention policy.

| Partition | Normal | Defective | Total |
|---|---:|---:|---:|
| Training | 4,073 | 418 | 4,491 |
| Development validation | 873 | 82 | 955 |
| Sealed held-out manifest | 848 | 90 | 938 |
| Total | 5,794 | 590 | 6,384 |

All 16 textures appear in each manifest. Zero cross-partition sample ID, recorded SHA-256 or related-group intersections were found. The manifest digests match Phase 3. This run accessed held-out manifest metadata only and ingested no held-out images, caption files or masks. Recorded earlier training, fitting, calibration and evaluation paths cite training or development inputs. This is source and record verification without an independent historical chain-of-custody audit. The [dataset provenance and CC BY 4.0 attribution](DATASET_REPORT.md) remain subject to the local archive release identity caveat. Same-source grouping does not create independent acquisition conditions.

## Binary detection

All five models scored 955 development images with zero HOLD. Metrics use frozen checkpoint thresholds and a common denominator. [Per-image predictions](../results/evidence/phase13-predictions.json) and [metrics, intervals and texture slices](../results/evidence/phase13-evaluation.json) are retained.

| Model | TN / FP / FN / TP | Accuracy | Precision | Recall | Specificity | F1 | Balanced accuracy | AUROC [grouped 95% CI] | AP |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| Custom CNN | 695 / 178 / 22 / 60 | .791 | .252 | .732 | .796 | .375 | .764 | .867 [.811, .913] | .615 |
| Binary ResNet18 | 791 / 82 / 3 / 79 | .911 | .491 | .963 | .906 | .650 | .935 | .984 [.973, .993] | .908 |
| Standard PatchCore | 803 / 70 / 25 / 57 | .901 | .449 | .695 | .920 | .545 | .807 | .871 [.822, .913] | .645 |
| PaDiM | 723 / 150 / 20 / 62 | .822 | .292 | .756 | .828 | .422 | .792 | .855 [.803, .900] | .588 |
| Enhanced PatchCore | 741 / 132 / 20 / 62 | .841 | .320 | .756 | .849 | .449 | .802 | .865 [.805, .915] | .679 |

## Provisional defect typing and combined inspection

The standalone classifier matched all 64 eligible provisional labels. Accuracy, macro precision, macro recall, macro F1, weighted F1 and coverage were each 100%. The Wilson 95% interval for overall correctness was 94.3%–100%. There were zero eligible Unknown calls. On the 18 unsupported defects, the model abstained on 13 and assigned an in-scope label to five. The earlier texture-only baseline matched 55/64. The previously observed normal-image diagnostic, local code disagreements and disputed category sensitivity remain in the [Phase 9 engineering record](PHASE_9_ENGINEERING.md).

| Provisional label | Eligible | Standalone correct | Standalone recall 95% CI | Combined correct |
|---|---:|---:|---:|---:|
| Bad Edge | 12 | 12 | .758–1.000 | 12 |
| Scratch | 11 | 11 | .741–1.000 | 11 |
| Knot Yarn | 9 | 9 | .701–1.000 | 7 |
| Broken Warp | 4 | 4 | .510–1.000 | 4 |
| Wrong Draw | 3 | 3 | .439–1.000 | 3 |
| Backfold | 9 | 9 | .701–1.000 | 9 |
| Repair Mark | 6 | 6 | .610–1.000 | 6 |
| Dirty, D12 subset | 10 | 10 | .722–1.000 | 9 |

The combined pipeline passed 791 normal images and three defects, and rejected 79 defects and 82 normal images. All 794 PASS results skipped typing and localisation. Perfect agreement among the 61 accepted eligible type predictions gives 61/64 correct joint results (95.3%, Wilson 95% CI 87.1%–98.4%). Of 161 REJECT results, 41 returned Unknown and all 161 were flagged for review and had original-resolution localisation artifacts. Five unsupported defects were assigned an in-scope category. Review frequency across all images was 16.9%. The full run yielded median 61.3 ms and p95 397.9 ms per pipeline call, with development mix and background verification distinct from the controlled matched benchmark.

## Localisation and research

The [original sample](../results/graphs/phase13_original.png), [heatmap](../results/graphs/phase13_heatmap.png) and [overlay](../results/graphs/phase13_overlay.png) preserve actual exploratory evidence. [Standalone localisation checks](../results/evidence/phase13-localisation.json) record finite maps and restored geometry for standard PatchCore, PaDiM and Enhanced PatchCore. Formal pixel AUROC, IoU and Dice are blocked by unresolved RGB-mask foreground semantics and independent adjudication.

The same-955-image exploratory AUROC delta for Enhanced minus standard PatchCore was -0.0064 (paired related-group 95% CI -0.0385 to 0.0218). Enhanced caught five more defects and created 62 more false positives. The evidence does not establish superiority. In the separate [Phase 6 controlled comparison](PHASE_6_REPORT.md), candidate AUROC was .862, paired delta was -.029, p95 was 85.55 ms over 30 trials against a 33.76 ms cap, and calibrated ECE was .035 versus .024. The small caption-extent slice recorded standard PatchCore 0/9 and Enhanced 1/9 detections. Prior border diagnostics also showed map maxima in the outer 10% for both on 27/27 caption-defined border cases. These are diagnostic slices. No independent cross-condition performance gap or critical-scene failure rate can be estimated.

| Charter KPI | Disposition |
|---|---|
| KPI-1 image AUROC | Not met in the controlled development comparison. Formal test blocked. |
| KPI-2 pixel localisation | Blocked by mask semantics and independent pixel evidence. |
| KPI-3 inference latency | Not met under the frozen research resource envelope. |
| KPI-4 critical-scene failure | Blocked by missing approved critical-scene definitions and independent outcomes. |
| KPI-5 cross-condition gap | Blocked by missing independent acquisition lineage. |
| KPI-6 calibration | Not met in the controlled development comparison. Enhanced ECE was worse than the reference. |

## Performance and production

| Matched condition | Phase 12 after | Phase 13 |
|---|---:|---:|
| Warm pipeline median / p95, 30 uploads | 188.9 / 314.7 ms | 197.4 / 368.7 ms |
| In-process HTTP median / p95, 30 uploads | 270.0 / 456.2 ms | 290.8 / 527.1 ms |
| SQLite transaction median / p95, 30 uploads | 1.78 / 1.98 ms | 1.80 / 3.33 ms |
| 30-image throughput | 59.28/min | 59.06/min |
| 100-image throughput | 116.06/min | 114.01/min |
| 100-image duration | 51.7 s | 52.63 s |
| Initial JavaScript bundle | 295.40 kB | 295.40 kB, 94.20 kB gzip |

[Stage timings](../results/evidence/phase13-inference.json) recorded cold model loads of 351 ms ResNet18, 284 ms PatchCore and 268 ms multiclass ResNet18. The separate [real loopback HTTP run](../results/evidence/phase13-http.json) measured 10.02 s from process start to readiness, 562 ms for the first defective request, and 30 warm uploads at 134.4 ms median and 242.6 ms p95. Different processes and warm-up paths affect comparability. Browser navigation is reported separately and depends on the development server, viewport and cache. The laptop runs Windows 11, Intel x64, 16 logical CPUs and about 15.6 GiB RAM. These timings characterise one local machine.

The [production runs](../results/evidence/phase13-production.json) accounted for all 130 items, with zero HOLD, skipped or remaining. The 30-image run finished in 30.48 s, with median/p95 item processing 177.6/593.0 ms. The 100-image run recorded 181.4/543.2 ms. Peak process RSS was 761/798 MiB. CPU sampled peaks were 351%/263%, where 100% represents one core. The 130 persisted inspection artifacts occupied 312,379,895 bytes, dominated by original PNGs and raw maps. All inspection IDs were distinct. Median elapsed time from session start to an item starting was 14.74 s and 26.42 s. These queue durations include intentional software pacing. The browser restart scenario recovered one completed and nine skipped items without resuming.

## API, storage and defensive checks

The [current OpenAPI snapshot](../results/evidence/phase13-openapi.json) describes authentication, model discovery, inspection, history, analysis, production and protected artifact routes. [Architecture](ARCHITECTURE.md) documents stage ownership and status. Local React and FastAPI were restarted. The frontend returned 200, API readiness returned ready, anonymous production access returned 401 and framing policy was DENY.

The live database was backed up using SQLite's online backup API and restored to an isolated runtime. All ten application tables matched, integrity check returned ok, foreign key violations were zero, and schema extensions 2 and 3 were present. The [restore record](../results/evidence/phase13-reproducibility.json) and [schema inventory](../results/evidence/phase12-environment.json) capture counts and actual schema. Live data was preserved. Tests cover role denial, expiry, cross-user restrictions, invalid uploads, protected artifacts, HOLD, preservation of REJECT on secondary faults, queue repair, duplicate prevention and audit logs.

[npm audit](../results/evidence/phase13-npm-audit.json) reported zero findings for the lockfile. The [69-package Python advisory sweep](../results/evidence/phase13-python-advisories.json) recorded Torch 2.11.0+cpu's upstream-base JIT advisory CVE-2025-3000 and three Setuptools 81.0.0 advisory records covering two issues. Application uploads are images. The model path loads trusted project checkpoints with weights-only deserialisation and does not invoke JIT. Residual package risks include untrusted build inputs and legacy installer paths. Retest compatible CPU builds and the Setuptools bound together before updating. This sweep has upstream-base metadata coverage for the CPU wheels.

## Verification and resources

- [Python regression](../results/evidence/phase13-python-tests.txt) passed 71 tests. [Vitest](../results/evidence/phase13-vitest.txt) passed 15 tests in four files. TypeScript, ESLint, Vite build, npm consistency and pip check passed.
- [Edge regressions](../results/evidence/phase13-edge.txt) passed six unique scenarios, with [desktop and 390px accessibility](../results/evidence/browser-regressions/phase12-accessibility.json), keyboard focus, reduced motion and no axe violations in the two inspected scopes. Includes existing model inspection, complete workflow, failure fixtures, production controls and restart, permissions, exports and responsive layouts. [Desktop inspection](../results/evidence/browser-regressions/phase12-inspection-desktop.png), [mobile production](../results/evidence/browser-regressions/phase12-production-mobile.png), [production history](../results/evidence/browser-regressions/phase11-history.png), and [Swagger](../results/evidence/browser-regressions/phase11-swagger.png) are representative captures. [Streamlit](../results/evidence/phase13-streamlit.png) inspected a real normal validation image with PASS.
- The existing browser suite initially refreshed Phase 8–10 browser outputs at their historical paths. The specs now use a separate evidence directory, overridable with FABINSPECT_BROWSER_EVIDENCE. Archived training results, graphs, evaluation predictions and checkpoint bytes were preserved.
- [ROC, PR and confidence intervals](../results/graphs/phase13_development_comparison.png), [dataset, error and texture slices](../results/graphs/phase13_dataset_errors_research.png), [binary confusion](../results/graphs/phase13_binary_confusion.png), [type confusion](../results/graphs/phase13_type_confusion.png) and [performance comparisons](../results/graphs/phase13_performance.png) are generated from observations. The Phase 12 false-positive and false-negative lists remain available.
- [Startup and reproduction commands](../README.md), [evidence register](../results/evidence/EVIDENCE_MANIFEST.csv), [traceability](REQUIREMENTS_TRACEABILITY.md), [risk register](RISK_REGISTER.md), and [acceptance plan](ACCEPTANCE_PLAN.md) index the next evidence collection. No consolidation was started.

Formal release requires guide approval of the LangFabric substitution and local/software scope, verified local stakeholder and problem evidence, CP1 and CP2 reviews, approved mask semantics, independent acquisition lineage, independent reviewer execution and human signatures. Wrong Draw and Broken Warp remain provisional. Texture confounding, low category support, normal false positives and unsupported defect overcalls constrain deployment and generalisation claims. The local evidence is ready for a separate resource collection.
