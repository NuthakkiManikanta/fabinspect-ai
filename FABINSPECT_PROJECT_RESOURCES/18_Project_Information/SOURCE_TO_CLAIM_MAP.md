# Source-to-claim map

| Source | Claim supported | Pending verification |
|---|---|---|
| CAPSTONE_CHARTER.md | Authoritative original scope, gates, targets and evidence | Guide sign-off and named local stakeholder |
| https://www.mvtec.com/company/research/datasets/mvtec-ad | Context for industrial anomaly detection and the original benchmark | Local textile inspection need |
| https://doi.org/10.1038/s41597-026-08651-9 | LangFabric paper, author and deposit provenance, and CC BY 4.0 for the dataset in Usage Notes | Match local extract to canonical release |
| https://github.com/yoyoulllll5/LangFabric | Authors describe academic/research availability | Exact version-specific dataset licence and archive checksum |
| results/dataset_verification/summary.json | Local measured counts and integrity | Semantic mask quality, acquisition groups and near duplicates |
| Stakeholder/reproduction evidence | Local impact and actual operating context once obtained | Pending |

## Annotation follow-up

| Source | Claim supported | Pending verification |
|---|---|---|
| LangFabric paper, Data Records and Human Labeling | D2 described as dirty, D6 as bad edge. Masks manually traced with LabelMe and reviewed. | Per-sample release-specific labels and intermediate pixel rule |
| Authors' LangFabric repository and paper Table 4 | Published split descriptions and cross-texture experiments | Applicability to this extract and independent capture groups |
| results/dataset_verification/annotation_samples.json | D2 local sidecar discrepancies and five grayscale-in-RGB histograms | Canonical sample IDs and adjudicated mask pixels |
| results/evidence/prior-source-checksums.txt | Source tree recheck agrees with original audit | Destination independently checked in results/evidence/local-checksums.json |

