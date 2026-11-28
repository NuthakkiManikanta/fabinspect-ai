# Verified bibliography and reference-to-implementation map

Publication metadata was checked against the publisher, author preprint, or original work. PDF links distinguish publisher and author copies. Local PDFs, where successfully retrieved, are evidence-reading copies. Apply the publisher or repository terms before redistribution.

## Dataset and implemented methods

[1] Y.-Q. Ni, P.-K. Huang, T.-G. Wang, W.-J. Wang, D. Liang, and C.-Y. Lin, “LangFabric: A Language-Annotated Multimodal Fabric Dataset for Fabric Defect Detection,” *Scientific Data*, 2026, doi: 10.1038/s41597-026-08651-9. Used for dataset and annotation provenance, including the gap between published codes and local captions. [Publisher manuscript PDF](https://www.nature.com/articles/s41597-026-08651-9_reference.pdf) · [Publication DOI](https://doi.org/10.1038/s41597-026-08651-9) · [Dataset deposit](https://doi.org/10.6084/m9.figshare.31878400)

[2] K. He, X. Zhang, S. Ren, and J. Sun, “Deep Residual Learning for Image Recognition,” in *Proc. IEEE Conf. Computer Vision and Pattern Recognition (CVPR)*, 2016, pp. 770–778, doi: 10.1109/CVPR.2016.90. Architecture reference for the binary and multiclass ResNet18 models and the anomaly backbones. FabInspect uses torchvision ImageNet weights where applicable. [Publisher DOI](https://doi.org/10.1109/CVPR.2016.90) · [Author PDF](https://arxiv.org/pdf/1512.03385)

[3] K. Roth, L. Pemula, J. Zepeda, B. Schölkopf, T. Brox, and P. Gehler, “Towards Total Recall in Industrial Anomaly Detection,” in *Proc. IEEE/CVF Conf. Computer Vision and Pattern Recognition (CVPR)*, 2022. Preprint doi: 10.48550/arXiv.2106.08265. Reference for normal-only patch memory, coreset sampling, anomaly scores, and localisation. The local baseline and experimental variant have their own saved configurations. [Conference paper](https://openaccess.thecvf.com/content/CVPR2022/html/Roth_Towards_Total_Recall_in_Industrial_Anomaly_Detection_CVPR_2022_paper.html) · [Author PDF](https://arxiv.org/pdf/2106.08265)

[4] T. Defard, A. Setkov, A. Loesch, and R. Audigier, “PaDiM: A Patch Distribution Modeling Framework for Anomaly Detection and Localization,” in *Pattern Recognition. ICPR International Workshops and Challenges*, 2021, pp. 475–489, doi: 10.1007/978-3-030-68799-1_35. Reference for per-location Gaussian modelling and Mahalanobis anomaly maps in the PaDiM baseline. [Springer publication](https://link.springer.com/chapter/10.1007/978-3-030-68799-1_35) · [Author PDF](https://arxiv.org/pdf/2011.08785)

## Charter context and additional related work

[5] P. Bergmann, K. Batzner, M. Fauser, D. Sattlegger, and C. Steger, “The MVTec Anomaly Detection Dataset: A Comprehensive Real-World Dataset for Unsupervised Anomaly Detection,” *Int. J. Comput. Vis.*, vol. 129, pp. 1038–1059, 2021, doi: 10.1007/s11263-020-01400-4. Original charter benchmark context. Phase 13 evaluated LangFabric and formal substitution remains pending. [Publisher](https://link.springer.com/article/10.1007/s11263-020-01400-4) · [Publisher PDF](https://link.springer.com/content/pdf/10.1007/s11263-020-01400-4.pdf)

[6] J. Silvestre-Blanes, T. Albero-Albero, I. Miralles, R. Pérez-Llorens, and J. Moreno, “A Public Fabric Database for Defect Detection Methods and Results,” *AUTEX Res. J.*, vol. 19, no. 4, 2019, doi: 10.2478/aut-2019-0035. Additional textile-related reference for future comparison. AITEX images were outside this project evidence collection and model development. [Publication](https://www.degruyterbrill.com/de/document/doi/10.2478/aut-2019-0035/html) · [University repository PDF](https://riunet.upv.es/server/api/core/bitstreams/52d318c8-921f-4172-ad2f-889effa7dd15/content)

## Implementation references

- LangFabric → [manifest grouping and preprocessing](../12_Implementation_Code/source/scripts/prepare_phase2.py), [dataset audit](../01_Dataset/DATASET_REPORT.md), [caption conflict follow-up](../01_Dataset/ANNOTATION_FOLLOWUP.md).
- ResNet → [binary model](../12_Implementation_Code/source/ai_engine/models/supervised.py), [multiclass model](../12_Implementation_Code/source/ai_engine/inference/defect_type.py), [feature backbone](../12_Implementation_Code/source/ai_engine/models/anomaly.py).
- PatchCore and PaDiM → [spatial inference](../12_Implementation_Code/source/ai_engine/models/anomaly.py), [fitting](../12_Implementation_Code/source/ai_engine/training/anomaly.py), [enhancement](../12_Implementation_Code/source/ai_engine/models/enhanced.py).

## Companion proceedings article and local copies

[7] P. Bergmann, M. Fauser, D. Sattlegger, and C. Steger, “MVTec AD — A Comprehensive Real-World Dataset for Unsupervised Anomaly Detection,” in *Proc. IEEE/CVF CVPR*, 2019, pp. 9584–9592, doi: 10.1109/CVPR.2019.00982. Companion context for the original benchmark requirement. [Conference PDF](https://openaccess.thecvf.com/content_CVPR_2019/papers/Bergmann_MVTec_AD_--_A_Comprehensive_Real-World_Dataset_for_Unsupervised_Anomaly_CVPR_2019_paper.pdf)

Local PDF copies are available for [ResNet](02-ResNet.pdf), [PatchCore](03-PatchCore.pdf), [PaDiM](04-PaDiM.pdf), [AITEX](06-AITEX.pdf) and the [2019 MVTec proceedings paper](07-MVTec-AD-CVPR.pdf). The LangFabric and 2021 MVTec publisher URLs returned non-PDF responses to the local download. The verified publication links remain available above.
