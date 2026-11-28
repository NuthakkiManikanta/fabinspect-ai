"""Vectorised Torch conversion that applies the Phase 2 RGB and normalisation rules."""
import numpy as np
import torch


class TensorTransform:
    def __init__(self, transform):
        self.transform = transform
        self.lookup = np.array(
            [[(value / 255 - mean) / std for value in range(256)]
             for mean, std in zip(transform.mean, transform.std, strict=True)],
            dtype=np.float32,
        )

    def __call__(self, path, *, partition="inference", rng=None):
        image = self.transform.prepare_rgb(path, partition=partition, rng=rng)
        return self.from_rgb(image)

    def from_rgb(self, image):
        data = self.lookup[np.arange(3), np.asarray(image)]
        return torch.from_numpy(np.ascontiguousarray(data.transpose(2, 0, 1)))
