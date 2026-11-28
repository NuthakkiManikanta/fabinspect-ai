"""Multi-scale learned features and aligned texture descriptors for CPU PatchCore."""
import math

import torch
import torch.nn.functional as F

from ai_engine.models.anomaly import nearest_distances


def grey_image(images, size):
    mean = images.new_tensor([.485, .456, .406]).view(1, 3, 1, 1)
    std = images.new_tensor([.229, .224, .225]).view(1, 3, 1, 1)
    rgb = (images * std + mean).clamp(0, 1)
    grey = (rgb * rgb.new_tensor([.299, .587, .114]).view(1, 3, 1, 1)).sum(1, keepdim=True)
    return F.interpolate(grey, size=(size, size), mode="area")


def lbp_histograms(grey, grid):
    padded = F.pad(grey, (1, 1, 1, 1), mode="reflect")
    height, width = grey.shape[-2:]
    offsets = [(0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (2, 1), (2, 0), (1, 0)]
    bits = torch.cat([padded[:, :, dy:dy + height, dx:dx + width] >= grey
                      for dy, dx in offsets], dim=1)
    transitions = (bits != bits.roll(1, dims=1)).sum(1)
    bins = torch.where(transitions <= 2, bits.sum(1), 9)
    hist = torch.stack([F.adaptive_avg_pool2d((bins == i).float(), grid) for i in range(10)], dim=1)
    return hist


def gabor_kernels(wavelengths, orientations):
    if orientations < 1 or not wavelengths or min(wavelengths) <= 0:
        raise ValueError("Invalid Gabor configuration")
    radius = math.ceil(max(wavelengths) * 1.15)
    y, x = torch.meshgrid(torch.arange(-radius, radius + 1, dtype=torch.float32),
                          torch.arange(-radius, radius + 1, dtype=torch.float32), indexing="ij")
    filters = []
    for wavelength in wavelengths:
        for direction in range(orientations):
            theta = math.pi * direction / orientations
            along = x * math.cos(theta) + y * math.sin(theta)
            across = -x * math.sin(theta) + y * math.cos(theta)
            envelope = torch.exp(-(along.square() + .65 * across.square()) / (2 * (.55 * wavelength) ** 2))
            kernel = envelope * torch.cos(2 * math.pi * along / wavelength)
            kernel -= kernel.mean()
            filters.append(kernel / kernel.square().sum().sqrt().clamp_min(1e-8))
    return torch.stack(filters)[:, None]


def gabor_descriptors(grey, kernels, grid):
    radius = kernels.shape[-1] // 2
    response = F.conv2d(F.pad(grey, (radius,) * 4, mode="reflect"), kernels.to(grey))
    return F.adaptive_avg_pool2d(response.abs(), grid)


class FeatureStream:
    """Cache common operations within a batch across research configurations."""
    def __init__(self, features, images):
        self.features = features
        self.images = images
        self.cache = {}

    def feature_groups(self, config):
        grid = config["grid"]
        key = (tuple(config["layers"]), grid, config["border"])
        if key not in self.cache:
            aligned = []
            for layer in config["layers"]:
                feature = self.features[layer - 1]
                if config["border"] == "reflect":
                    pooled = F.avg_pool2d(F.pad(feature, (1, 1, 1, 1), mode="reflect"), 3, stride=1)
                else:
                    pooled = F.avg_pool2d(feature, 3, stride=1, padding=1, count_include_pad=False)
                aligned.append(F.interpolate(pooled, (grid, grid), mode="bilinear", align_corners=False))
            self.cache[key] = torch.cat(aligned, 1).permute(0, 2, 3, 1).contiguous()
        groups = {"deep": self.cache[key]}
        if config["texture"]:
            side = config["texture_side"]
            if ("grey", side) not in self.cache:
                self.cache["grey", side] = grey_image(self.images, side)
            grey = self.cache["grey", side]
        for name in config["texture"]:
            texture_key = (name, grid, side, tuple(config["gabor_wavelengths"]), config["gabor_orientations"])
            if texture_key not in self.cache:
                if name == "lbp":
                    feature = lbp_histograms(grey, (grid, grid))
                elif name == "gabor":
                    filters = gabor_kernels(config["gabor_wavelengths"], config["gabor_orientations"])
                    feature = gabor_descriptors(grey, filters, (grid, grid))
                else:
                    raise ValueError(f"Unknown texture descriptor: {name}")
                self.cache[texture_key] = feature.permute(0, 2, 3, 1).contiguous()
            groups[name] = self.cache[texture_key]
        return groups


def embedding_parameters(candidates, config, generator):
    width = candidates["deep"].shape[-1]
    indices = torch.randperm(width, generator=generator)[:config["deep_dims"]].sort().values
    parameters = {"indices": indices, "means": {}, "scales": {}}
    for key, values in candidates.items():
        data = values.index_select(-1, indices) if key == "deep" else values
        parameters["means"][key] = data.mean(0)
        parameters["scales"][key] = data.std(0, unbiased=False).clamp_min(.003 if key != "deep" else .03)
    return parameters


def fuse(groups, parameters, config):
    embeddings = []
    for key, values in groups.items():
        if key == "deep":
            values = values.index_select(-1, parameters["indices"])
        normal = ((values - parameters["means"][key]) / parameters["scales"][key])
        weight = 1.0 if key == "deep" else config["texture_weight"] / math.sqrt(len(config["texture"]))
        embeddings.append(normal * (weight / math.sqrt(values.shape[-1])))
    return torch.cat(embeddings, dim=-1)


def image_scores(maps, config):
    flat = maps.flatten(1)
    if config["score"] == "max":
        return flat.amax(1)
    if config["score"] != "top":
        raise ValueError("Unknown image-score aggregation")
    count = max(1, math.ceil(flat.shape[1] * config["top_fraction"]))
    return flat.topk(count, dim=1).values.mean(1)


def enhanced_maps(features, images, parameters, config, *, stream=None):
    stream = stream if stream is not None else FeatureStream(features, images)
    values = fuse(stream.feature_groups(config), parameters, config)
    maps = nearest_distances(values, parameters["bank"], config["query_chunk"], config["bank_chunk"])
    return image_scores(maps, config), maps
