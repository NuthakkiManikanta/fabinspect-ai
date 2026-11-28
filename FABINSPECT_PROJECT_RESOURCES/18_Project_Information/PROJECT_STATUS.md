# Project status

2026-11-27. Phase 1 technical work is complete. The workspace passes a normal-user write probe. The dataset and charter match the prior SHA-256 inventory. One isolated Python 3.13 environment passes pip check and all five existing tests. See [Phase 1 report](PHASE_1_REPORT.md).

Phase 2 awaits user authorisation and applicable university approval. The prototype target is 28 November 2026 and remains subject to phase authorisation. CP1 Gate 1 is pending, including guide approval for LangFabric, fabric-only inspection and software-only local inference. The local problem-validation record, named stakeholder and operational owner, team assignments, dependency confirmation and independent reviewer remain open. D2 label and mask encoding issues restrict affected multiclass and pixel-level work.

## Exploratory Phase 2

2026-11-27. Exploratory dataset preparation is complete under user authorisation. The binary development partition is fixed, and data, graphs and verification evidence are recorded in the [Phase 2 report](PHASE_2_REPORT.md). CP1 Gate 1 and the scope changes remain pending. The held-out split is reserved for final exploratory comparisons. Source lineage, D2 label reconciliation and an approved mask protocol remain open. Phase 3 requires separate user authorisation. No model training or formal capstone implementation was started.

## Exploratory Phase 3

2026-11-27. Full-data CPU training and validation are complete for the custom CNN and official ImageNet-pretrained ResNet18. Both validated checkpoints and the single-image CLI are usable. ResNet18 led the exploratory validation comparison with AUROC 0.9841 and balanced accuracy 0.9347 at its selected validation threshold. The held-out partition remains reserved. Formal CP1 Gate 1, scope approval, problem validation and stakeholder ownership remain pending. Phase 4 awaits separate user authorisation. [Phase 3 report](PHASE_3_REPORT.md)

## Exploratory Phase 4

2026-11-27. PatchCore and PaDiM were fitted on the full normal-only reference. The frozen artifacts reload without fitting and the four-model CLI can export anomaly maps. Validation AUROC was 0.8710 for PatchCore and 0.8545 for PaDiM. All 27 tests passed. CP1 Gate 1, guide and stakeholder approvals, mask interpretation and acquisition independence remain open. Phase 5 awaits separate authorisation. [Phase 4 report](PHASE_4_REPORT.md)

## Exploratory Phase 5

2026-11-27. Frozen four-model validation and paired confidence analysis are complete. The six-page Streamlit demo started on localhost:8501 and passed health and live browser localisation checks. Thirty matched laptop CPU trials were recorded for each model. Thirty-four automated tests passed. Held-out image contents stayed reserved. The original charter and frozen baseline artifacts were verified. Guide approvals, stakeholder validation, the mask protocol and independent acceptance remain pending. CP1 Gate 1 and formal CP1 Gate 2 are pending. Phase 6 awaits separate authorisation. [Phase 5 report](PHASE_5_REPORT.md)

## Exploratory Phase 6

2026-11-27. The selected A2_GABOR candidate was refitted on all 4,073 normal training images. On the separate development evaluation groups it achieved AUROC 0.862 and exceeded the frozen laptop latency cap. The candidate is retained for research and ResNet18 remains the demo default. CP1 Gates 1 and 2 and formal O3 approval remain pending. Phase 7 awaits separate authorisation. [Phase 6 report](PHASE_6_REPORT.md)

## Exploratory Phase 7

2026-11-27. Implemented the local FastAPI and SQLite vertical slice with authenticated five-model inspection, persistent history, protected localisation, analytics and CSV. Real loopback uploads and timing measurements used isolated verification data. The existing Streamlit demo remains available through its launcher. No production history or default credentials were seeded. CP1 Gates 1 and 2, scope approval, local stakeholder validation, the RGB mask protocol and independent acceptance remain pending. Phase 8 awaits separate authorisation. [Phase 7 report](PHASE_7_REPORT.md)

## Exploratory Phase 8

2026-11-27. Exploratory Phase 8 frontend and API integration are complete. Edge verified all five models, three anomaly localisation workflows, a mixed batch, persistent history and exports. Ten frontend tests and 56 Python tests passed. See the [engineering notes](PHASE_8_ENGINEERING.md) and the [Phase 8 verification report](PHASE_8_REPORT.md). CP1 Gates 1 and 2 remain pending. Phase 9 requires separate authorisation.


## Exploratory Phase 9

2026-11-27. Trained and integrated a separate frozen-ImageNet eight-class ResNet18 with provisional caption targets and a manual-review threshold. The related-image screen excluded 82 training images and retained 241 training and 64 validation images. The model matched all 64 provisional labels on development validation, while the texture-only baseline matched 55. Six of nine same-texture normal diagnostics received a defect type. The new and original browser workflows passed, along with 61 Python tests, 11 frontend tests, TypeScript, ESLint and the local build. CP1 Gates 1 and 2, independent annotation review and acceptance remain pending. Phase 10 awaits separate authorisation. [Phase 9 engineering evidence](PHASE_9_ENGINEERING.md)

## Exploratory Phase 10

2026-11-27. Complete Fabric Inspection now defaults to one upload with Binary ResNet18 detection, provisional defect typing and protected PatchCore maps for REJECT. A backed-up SQLite extension preserves original records and supports combined batch, history, analytics and export. In full development validation, detection was 91.10% accurate and the combined decision and type matched 61 of 64 supported provisional labels. Three defects passed and 82 normal images were rejected. CP1 Gates 1 and 2, independent annotation review, RGB mask validation and formal acceptance remain pending. This completes the ten-phase exploratory plan. [Phase 10 engineering evidence](PHASE_10_ENGINEERING.md)

## Exploratory Phase 11 extension

2026-11-27. Added the local Production Line and Production History workflows as a user-authorised extension to the completed ten-phase roadmap. The worker uses the existing complete inspection pipeline. The 12-, 30- and 100-image experiments committed all 142 planned inspections without duplicate inspection IDs. The backed-up SQLite extension preserved all pre-existing rows in the migration comparison. CP1 Gates 1 and 2, annotation and pixel-level validation, and independent acceptance remain pending. Phase 12 requires separate authorisation. [Phase 11 engineering evidence](PHASE_11_ENGINEERING.md)

## Exploratory Phase 12 extension

2026-11-27. Verified the 955-image frozen development results against the current pipeline with zero decision or score changes. Added event-driven production pacing, faster lossless artifact encoding, deferred React routes, defensive headers and keyboard focus. The matched 100-image local simulation reached 116.1 inspections/min versus 78.1 before. No experimental threshold was activated. The SQLite backup restored with no changed or missing rows. CP1 Gates 1 and 2, formal annotation and pixel validation, independent acceptance, and compatible CPU dependency upgrades remain open. Phase 13 requires separate authorisation. [Phase 12 engineering evidence](PHASE_12_ENGINEERING.md)

## Exploratory Phase 13 extension

2026-11-27. Evaluated six frozen models using the 955-image LangFabric development partition and reproduced the local performance, browser workflows and database restore. The combined pipeline rejected 79/82 defects, falsely rejected 82/873 normal images and produced original-resolution maps on 161/161 rejects. Standalone typing matched 64/64 provisional labels and the combined decision and type matched 61/64. The paired development comparison did not establish Enhanced PatchCore superiority. The 938-image held-out partition remains sealed. Guide scope approval, stakeholder validation, all formal gates, mask validation and independent acceptance remain pending. Awaiting separate authorisation for resource consolidation or further work. [Phase 13 engineering evidence](PHASE_13_ENGINEERING.md)
