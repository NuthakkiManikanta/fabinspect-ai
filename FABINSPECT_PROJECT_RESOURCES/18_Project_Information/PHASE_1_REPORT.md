# Phase 1 report

2026-11-27. Technical verification complete. Formal CP1 Gate 1 approval pending.

## Dataset and charter

A normal-user write probe passed. The 336 existing files matched the source and saved SHA-256 manifest. The merge added 13,022 files. The destination matched all 13,358 entries with zero missing, extra or changed paths. The original charter matched SHA-256 `edf68583ca545a72862b54f9650e0e4a30abd20df4f59bad6bd4cc2d77d231e4`.

The extract contains 6,384 JPEG inputs (5,794 normal and 590 defective), 590 PNG masks and 6,384 text annotations. The preserved audit reports 16 texture categories and 12 distinct reported defect names across 13 code/name combinations. Those combinations still require label reconciliation. The original audit and its per-file inventory are in [dataset verification](../results/dataset_verification). The [destination checksum result](../results/evidence/local-checksums.json) ties that audit to this workspace.

## Environment and tests

The sole project environment is `.venv` on Python 3.13.0. Pip 24.2 was restored from Python's bundled wheel. The existing Pillow 11.3.0 package and metadata were copied into isolated site-packages for offline setup. Pip check passed, and all five existing tests passed for valid pairs, unreadable files, duplicates, missing annotations and mask dimensions. See the [test log](../results/evidence/local-tests.txt) and [environment report](ENVIRONMENT_REPORT.md).

## Open technical work and approvals

D2 labels conflict and RGB masks contain intermediate values with unresolved semantics. Binary classification may be planned using the verified folder-level labels. Affected multiclass work and formal pixel-level evaluation require an annotation protocol. The exact published archive identity and capture-group lineage remain unverified. See [annotation follow-up](ANNOTATION_FOLLOWUP.md).

The [traceability matrix](REQUIREMENTS_TRACEABILITY.md) retains the original obligations. Guide approval is pending for LangFabric, fabric-only inspection and software-only local inference. CP1 Gate 1 requires a versioned reproduction of the local limitation or signed validation from a named stakeholder, plus confirmation of the deployment stakeholder, decision owner, scope, evidence and acceptance plan. Phase 2 awaits user authorisation and applicable university approval. Phase 1 did not start partitioning, training or prototype implementation. The prototype deadline does not establish research or charter compliance.

Repeat verification with the commands in the [README](../README.md).

