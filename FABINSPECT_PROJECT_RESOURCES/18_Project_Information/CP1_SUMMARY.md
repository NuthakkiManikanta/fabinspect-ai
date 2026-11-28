# CP1 exploratory summary

FabInspect AI now has a working local inspection vertical slice for textile images. It applies four frozen model artifacts to normal and defective validation samples or local image uploads. PatchCore and PaDiM return exploratory anomaly localisation. Sequential batch inspection supports per-image PASS, REJECT and HOLD decisions and CSV export. Launch it with `run_demo.bat` at [localhost:8501](http://localhost:8501).

## Evidence across the first five phases

1. Phase 1 established and verified LangFabric, the original charter, an isolated Python environment and traceability.
2. Phase 2 fixed seed-42 development partitions, screened related images, and exercised preprocessing and leakage controls.
3. Phase 3 trained both supervised baselines on the full authorised development data.
4. Phase 4 fitted the PatchCore and PaDiM CPU references with all 4,073 normal training images.
5. Phase 5 reproduced the four result streams, compared them in a grouped paired evaluation, and integrated the working Streamlit application.

ResNet18 leads image-level validation AUROC at 0.984. The frozen CPU PatchCore adaptation is the proposed architectural reference for the next research phase, alongside PaDiM and the stronger supervised image-level comparator. [Phase 5 report](PHASE_5_REPORT.md)

## Approval and CP2 entry conditions

CP1 Gate 1 and formal CP1 Gate 2 remain pending. The local stakeholder and decision owner have not been confirmed. The LangFabric substitution, fabric-only scope and software-only inference still require guide approval and local problem evidence. The RGB annotation interpretation, capture lineage, critical-case definitions, independent evidence and acceptance review remain outstanding.

For a separately authorised Phase 6, keep the frozen references and the held-out images reserved. Test multiscale features, texture and border handling with controlled ablations on development evidence. Prioritise the observed tiny-defect misses and false positives on T1. Select candidate settings using development data and freeze assets before any final test opening. [Baseline evaluation protocol](BASELINE_EVALUATION_PROTOCOL.md)
