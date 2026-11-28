"""CPU PatchCore and PaDiM feature extraction, fitting and scoring."""
import math

import torch
from torch import nn
import torch.nn.functional as F
from torchvision.models import resnet18


class SpatialBackbone(nn.Module):
    def __init__(self, state):
        super().__init__()
        base = resnet18(weights=None)
        if state is not None:
            base.load_state_dict(state)
        self.stem = nn.Sequential(base.conv1, base.bn1, base.relu, base.maxpool)
        self.layer1, self.layer2, self.layer3 = base.layer1, base.layer2, base.layer3
        self.requires_grad_(False).eval()

    def forward(self, images):
        first = self.layer1(self.stem(images))
        second = self.layer2(first)
        return first, second, self.layer3(second)


def patch_embeddings(features):
    _, second, third = features
    second = F.avg_pool2d(second, 3, stride=1, padding=1, count_include_pad=False)
    third = F.avg_pool2d(third, 3, stride=1, padding=1, count_include_pad=False)
    third = F.interpolate(third, size=second.shape[-2:], mode="bilinear", align_corners=False)
    return torch.cat((second, third), dim=1).permute(0, 2, 3, 1).contiguous()


def padim_embeddings(features, dimensions):
    target = features[0].shape[-2:]
    parts = []
    offset = 0
    for feature in features:
        width = feature.shape[1]
        indices = dimensions[(dimensions >= offset) & (dimensions < offset + width)] - offset
        if indices.numel():
            selected = feature.index_select(1, indices)
            parts.append(F.interpolate(selected, size=target, mode="nearest"))
        offset += width
    return torch.cat(parts, dim=1).permute(0, 2, 3, 1).contiguous()


def coreset(candidates, size, projection_dim, seed):
    """Projected farthest-first selection over the seeded candidate sample."""
    if candidates.ndim != 2 or not 0 < size <= len(candidates) or projection_dim < 1:
        raise ValueError("Invalid coreset configuration")
    generator = torch.Generator().manual_seed(seed)
    projection = torch.randn(candidates.shape[1], projection_dim, generator=generator)
    projected = candidates @ (projection / math.sqrt(projection_dim))
    norms = projected.square().sum(1)
    index = int(torch.randint(len(candidates), (1,), generator=generator))
    nearest = torch.full_like(norms, float("inf"))
    indices = []
    for _ in range(size):
        indices.append(index)
        distance = norms + norms[index] - 2 * torch.mv(projected, projected[index])
        nearest = torch.minimum(nearest, distance.clamp_min_(0))
        nearest[indices[-1]] = -1
        index = int(nearest.argmax())
    return candidates[indices].contiguous(), torch.tensor(indices)


def nearest_distances(embedding, bank, query_chunk=512, bank_chunk=2048):
    if query_chunk < 1 or bank_chunk < 1 or not len(bank):
        raise ValueError("Nearest-neighbour bank and chunks must be nonempty")
    flat = embedding.reshape(-1, embedding.shape[-1])
    blocks = bank.split(bank_chunk)
    squared = [block.square().sum(1) for block in blocks]
    result = []
    for query in flat.split(query_chunk):
        norms = query.square().sum(1, keepdim=True)
        minimum = torch.full((len(query),), float("inf"), dtype=query.dtype, device=query.device)
        for block, bank_norm in zip(blocks, squared, strict=True):
            distance = norms + bank_norm - 2 * (query @ block.T)
            minimum = torch.minimum(minimum, distance.min(1).values)
        result.append(minimum.clamp_min_(0).sqrt_())
    return torch.cat(result).reshape(embedding.shape[:-1])


class GaussianMoments:
    """Merge centred batch moments per spatial coordinate."""
    def __init__(self):
        self.count = 0
        self.mean = None
        self.m2 = None

    def update(self, embedding):
        batch, height, width, channels = embedding.shape
        values = embedding.reshape(batch, height * width, channels).transpose(0, 1)
        mean = values.mean(1)
        centred = values - mean[:, None, :]
        moment = torch.bmm(centred.transpose(1, 2), centred)
        if self.count == 0:
            self.mean = mean
            self.m2 = moment
            self.shape = (height, width)
        else:
            total = self.count + batch
            delta = mean - self.mean
            self.m2 += moment + delta.unsqueeze(2) * delta.unsqueeze(1) * (self.count * batch / total)
            self.mean += delta * (batch / total)
        self.count += batch

    def finalize(self, regularisation):
        if self.count < 2 or regularisation <= 0:
            raise ValueError("Gaussian fitting needs two samples and positive regularisation")
        covariance = self.m2 / (self.count - 1)
        covariance.diagonal(dim1=1, dim2=2).add_(regularisation)
        return self.mean, torch.linalg.cholesky(covariance)


def mahalanobis(embedding, mean, cholesky):
    batch, height, width, channels = embedding.shape
    delta = embedding.reshape(batch, height * width, channels).permute(1, 2, 0) - mean.unsqueeze(2)
    whitened = torch.linalg.solve_triangular(cholesky, delta.contiguous(), upper=False)
    return whitened.square().sum(1).sqrt().T.reshape(batch, height, width)


def smooth_maps(maps, sigma):
    if sigma < 0:
        raise ValueError("Smoothing sigma must be nonnegative")
    if sigma == 0:
        return maps
    radius = math.ceil(3 * sigma)
    offsets = torch.arange(-radius, radius + 1, device=maps.device, dtype=maps.dtype)
    gaussian = (-0.5 * (offsets / sigma).square()).exp()
    gaussian /= gaussian.sum()
    source = maps[:, None]
    source = F.conv2d(F.pad(source, (radius, radius, 0, 0), mode="replicate"),
                     gaussian.reshape(1, 1, 1, -1))
    return F.conv2d(F.pad(source, (0, 0, radius, radius), mode="replicate"),
                    gaussian.reshape(1, 1, -1, 1)).squeeze(1)


def score_maps(model, features, parameters, config):
    if model == "patchcore":
        maps = nearest_distances(patch_embeddings(features), parameters["bank"],
                                 config["query_chunk"], config["bank_chunk"])
        scores = maps.flatten(1).amax(1)
    elif model == "padim":
        embedding = padim_embeddings(features, parameters["dimensions"])
        maps = mahalanobis(embedding, parameters["mean"], parameters["cholesky"])
        scores = smooth_maps(maps, config["sigma"]).flatten(1).amax(1)
    else:
        raise ValueError(f"Unknown anomaly model: {model}")
    return scores, maps
