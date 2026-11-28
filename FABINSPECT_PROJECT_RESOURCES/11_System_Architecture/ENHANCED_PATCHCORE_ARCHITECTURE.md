# Enhanced PatchCore architecture

## Research model

The selected A2_GABOR configuration uses the frozen ImageNet ResNet18 from the Phase 4 PatchCore artifact. At 224 × 224, its layer2 and layer3 grids are 28 × 28 × 128 and 14 × 14 × 256. Each receives 3 × 3 bounded neighbourhood averaging. Bilinear alignment of layer3 to 28 × 28 gives 384 concatenated channels. The higher-resolution pilots also use layer1, producing a 56 × 56 grid with 448 channels. Bounded pooling excludes artificial pad values. The reflect ablations reflect the feature boundary before pooling and preserve the complete output grid.

The texture branches recover RGB from the frozen ImageNet normalisation and pool grayscale to 112 × 112. The LBP branch compares each pixel with its eight neighbours and assigns rotation-invariant uniform patterns to bins 0–8 and remaining patterns to bin 9. For each location, spatial pooling yields ten proportions. The Gabor branch uses two wavelengths (4 and 8 grayscale pixels) and four evenly spaced orientations. It applies eight zero-mean, unit-norm cosine Gaussian kernels and pools absolute responses to the chosen deep-feature grid. The selected model includes the eight Gabor channels. [Ojala et al., uniform LBP](https://doi.org/10.1109/TPAMI.2002.1017623) · [Daugman, oriented filters](https://doi.org/10.1364/JOSAA.2.001160)

For each feature group, centre by training candidate mean and divide by its training-only channel standard deviation with a floor. Divide group vectors by the square root of their dimensionality. Deep features have weight 1, and the total texture weight is 0.35 divided among texture branches by the square root of branch count. The compact variants use 96 seeded deep channels and apply no PCA. A2_GABOR combines 96 deep channels with eight Gabor responses.

## Fitting and inference

```text
For each normal training batch:
    extract frozen spatial backbone features once
    reuse aligned feature groups across configurations
    sample eight spatial positions per image and grid with seeded randomness
For each distinct embedding:
    select channels and fit normalisation from sampled normal patches
    fuse groups and choose projected farthest-first coreset
For each image:
    align and fuse features using frozen settings and scales
    compute chunked nearest-bank Euclidean distances
    reduce by max or mean of the highest 0.5% of spatial scores
    compare raw score with the tuning-only threshold
    optionally apply the separate calibration mapping
    return raw spatial grid plus original-resolution exploratory display maps
```

The bank retains 768 A2_GABOR vectors in the original 104-dimensional fused space. Selection operates in a 32-dimensional seeded random projection. Exact nearest-neighbour scoring costs roughly O(PBD), where P is grid positions, B is bank size and D is embedding dimensions. Chunking bounds the distance matrix to the configured query and bank blocks. Coreset selection costs roughly O(NBR) in the projected space, with N normal candidate patches and R projection dimensions. The backbone pass and the Gabor convolutions are additional costs. Inference uses the existing aspect-ratio-preserving preprocessing and restores map geometry with bilinear interpolation and padding removal. No edge pixels are masked. The display smoothing, quantile colour scale and candidate regions remain distinct from raw anomaly scores.

This is an exploratory adaptation of PatchCore. Its reference comparison uses the frozen Phase 4 CPU implementation, with authentic published PatchCore noted separately. Neither a scientific novelty claim nor a formal segmentation claim follows from these experiments. [Roth et al., PatchCore](https://arxiv.org/abs/2106.08265)

## Calibration and isolation

The original validation partition is assigned into group-disjoint tuning, calibration and evaluation subsets inside Phase 6. Tuning determines the ablation winner and final raw threshold. A fixed logistic mapping uses the calibration subset alone with a training-style standardisation of raw values. Its probability reliability is checked on the evaluation subset. Raw anomaly scores remain available and the decision uses the raw threshold. See the [ablation study](ABLATION_STUDY.md) for the actual findings and the [frozen protocol](BASELINE_EVALUATION_PROTOCOL.md) for formal prerequisites.
