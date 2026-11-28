"""Standalone, image-only defect type inference."""
from time import perf_counter
from pathlib import Path

import torch
from torch import nn
from torchvision.models import resnet18
from torchvision.transforms import v2

from ai_engine.inference.inspection import decode_image

CLASSES = ("Bad Edge", "Scratch", "Knot Yarn", "Broken Warp", "Wrong Draw", "Backfold", "Repair Mark", "Dirty")
VERSION = "phase9-provisional-v1"
UNKNOWN = "Unknown defect type — Manual review required."
NAME = "Multiclass ResNet18"
PREPROCESS = {"size": [224, 224], "mean": [.485, .456, .406], "std": [.229, .224, .225]}
CHECKPOINT = Path(__file__).resolve().parents[2] / "checkpoints/resnet18_defect_type_best.pth"


def preprocess(augment=False):
    transforms = [v2.Resize(PREPROCESS["size"], antialias=True)]
    if augment:
        transforms.append(v2.ColorJitter(brightness=.08, contrast=.08))
    transforms.extend([v2.ToImage(), v2.ToDtype(torch.float32, scale=True),
                       v2.Normalize(PREPROCESS["mean"], PREPROCESS["std"])])
    return v2.Compose(transforms)


def backbone():
    network = resnet18(weights=None)
    network.fc = nn.Identity()
    return network.requires_grad_(False).eval()


def policy(scores, top, threshold):
    if threshold is None or scores[top] < threshold:
        return None, "UNKNOWN"
    return CLASSES[top], "CLASSIFIED"


class Predictor:
    def __init__(self, path=CHECKPOINT):
        state = torch.load(path, weights_only=True, map_location="cpu")
        threshold = state["threshold"]
        if (tuple(state["classes"]) != CLASSES or state["version"] != VERSION
                or state["preprocess"] != PREPROCESS
                or (threshold is not None and not 0 <= threshold <= 1)):
            raise ValueError("Incompatible defect type checkpoint")
        self.threshold = threshold
        self.network = backbone()
        self.network.load_state_dict(state["backbone"], strict=True)
        self.head = nn.Linear(512, len(CLASSES)).eval()
        self.head.load_state_dict(state["head"], strict=True)
        self.transform = preprocess()

    @torch.inference_mode()
    def predict(self, content):
        start = perf_counter()
        try:
            image = decode_image(content)
        except ValueError:
            return self.result(start, "INVALID_IMAGE", message="Upload a complete JPEG or PNG image.")
        return self.predict_image(image, start=start)

    @torch.inference_mode()
    def predict_image(self, image, *, start=None):
        start = perf_counter() if start is None else start
        logits = self.head(self.network(self.transform(image).unsqueeze(0)))[0]
        if not torch.isfinite(logits).all():
            return self.result(start, "UNKNOWN", message=UNKNOWN)
        scores = logits.softmax(0).tolist()
        top = max(range(len(scores)), key=scores.__getitem__)
        category, status = policy(scores, top, self.threshold)
        return self.result(start, status, category, scores[top], dict(zip(CLASSES, scores)),
                           UNKNOWN if category is None else None)

    def result(self, start, status, category=None, score=None, scores=None, message=None):
        return {"category": category, "status": status, "score": score, "scores": scores,
                "score_type": "Uncalibrated softmax score", "threshold": self.threshold, "message": message,
                "model": NAME, "version": VERSION, "inference_seconds": perf_counter() - start}

