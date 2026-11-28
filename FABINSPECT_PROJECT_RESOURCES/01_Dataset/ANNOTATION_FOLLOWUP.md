# Annotation and release follow-up

## Defect labels

The paper's Data Records section specifies D2 as dirty and D6 as bad edge. The local D2 cohort contains 45 dirty captions, including `T1-D2-001`, and 99 bad edge captions, including `T12-D2-001`. The paper's table and author repository list Cut among the categories, while the local captions contain Line. A texture-dependent rename, caption substitution or old-release explanation would require evidence. Record both original fields and ask the publisher for a version-specific per-sample manifest and correction notice. Defer assigning supervised multiclass ground truth for unresolved records. [LangFabric paper](https://www.nature.com/articles/s41597-026-08651-9_reference.pdf) · [Authors' repository](https://github.com/yoyoulllll5/LangFabric)

## Segmentation encoding

The paper describes manually traced LabelMe annotations reviewed by a textile expert. Published examples show light defect areas against dark background. The paper and repository documentation inspected here did not specify how to classify intermediate PNG values or provide a verified decoder for this extract. Five original masks were read and analysed without conversion. All five store equal R/G/B channels at every pixel, so they are grayscale intensities stored in RGB. Each contains exactly black, exactly white and intermediate intensities. The decoded metadata had no additional keys in these samples.

| Sample | Distinct intensities | Black pixels | White pixels | Intermediate pixels |
|---|---:|---:|---:|---:|
| T1-D2-001 | 135 | 1,041,211 | 6,632 | 733 |
| T12-D2-001 | 109 | 400,063 | 644,601 | 3,912 |
| T13-D1-001 | 109 | 1,018,200 | 23,934 | 6,442 |
| T11-D7-001 | 141 | 1,043,933 | 3,827 | 816 |
| T1-D12-029 | 240 | 991,872 | 53,573 | 3,131 |

A white-only and a nonzero rule select different pixels. Neither rule nor a midpoint threshold has been approved. Request the original polygon annotations or canonical mask export, exact intermediate-value and ignore-pixel rules, and a few adjudicated pixel examples. Verify alignment and representative edge samples before computing IoU. Preserve original PNGs. Raw observations are in `../results/dataset_verification/annotation_samples.json`. [LangFabric paper, Human Labeling and figures](https://www.nature.com/articles/s41597-026-08651-9_reference.pdf)

## Provenance

The paper's Usage Notes explicitly license the dataset under CC BY 4.0 and cite Figshare DOI `10.6084/m9.figshare.31878400`. The author repository confirms the deposit and documents train/test splits. The paper gives texture-group assignments for its cross-texture experiments. The local extract has no physical split directories or manifest, so published experiment assignments and local organisation are separate evidence. The version-2 Figshare item/API and DataCite metadata were unavailable during this check. The local version and archive checksum remain unidentified. Retain attribution and change records. [LangFabric paper](https://www.nature.com/articles/s41597-026-08651-9_reference.pdf) · [Figshare deposit](https://doi.org/10.6084/m9.figshare.31878400)
