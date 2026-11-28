"""Four-model validation verification and grouped paired statistics."""
import csv
from itertools import combinations
import json

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score
import torch

from ai_engine.data.preprocessing import load_manifest
from ai_engine.evaluation.binary import binary_score_metrics
from ai_engine.inference.inspection import ANOMALY, MODELS
from ai_engine.training.supervised import sha256

METRICS = ("accuracy", "balanced_accuracy", "precision", "recall", "f1", "specificity",
           "auroc", "average_precision", "false_positive_rate", "false_negative_rate")
EXPECTED = {
    "cnn": (0.867, 76.4, 73.2, 13.7),
    "resnet18": (0.984, 93.5, 96.3, 41.9),
    "patchcore": (0.871, 80.7, 69.5, 52.0),
    "padim": (0.854, 79.2, 75.6, 49.4),
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def verify_frozen(project, validation, verify_reported=True):
    """Load only development predictions and verify identity, thresholds and reports."""
    phase4 = read_json(project / "results/metrics/phase4/comparison.json")
    samples = [row["sample_id"] for row in validation]
    truth = np.array([row["binary_label"] == "defective" for row in validation], dtype=np.int64)
    if len(samples) != len(set(samples)) or (verify_reported and (len(samples), int(truth.sum())) != (955, 82)):
        raise ValueError("Unexpected validation population")
    records, probabilities = {}, {}
    validation_hash = sha256(project / "dataset/manifests/validation.csv")
    for key, (_, artifact) in MODELS.items():
        phase = "phase4" if key in ANOMALY else "phase3"
        metrics = project / "results/metrics" / phase
        saved = read_json(metrics / f"{key}.json")
        path = project / "checkpoints" / artifact
        state = torch.load(path, map_location="cpu", weights_only=True)
        threshold = saved["decision_threshold"] if key in ANOMALY else saved["threshold"]
        if state["decision_threshold"] != threshold or state["manifest_sha256"]["validation"] != validation_hash:
            raise ValueError(f"Saved operating point or manifest mismatch for {key}")
        with (metrics / f"{key}_predictions.csv").open(encoding="utf-8", newline="") as stream:
            predictions = list(csv.DictReader(stream))
        if ([row["sample_id"] for row in predictions] != samples or
                [int(row["label"]) for row in predictions] != truth.tolist() or
                [row["image_path"] for row in predictions] != [row["image_path"] for row in validation]):
            raise ValueError(f"Validation alignment mismatch for {key}")
        field = "anomaly_score" if key in ANOMALY else "defective_probability"
        scores = probabilities[key] = np.array([float(row[field]) for row in predictions])
        if not np.isfinite(scores).all():
            raise ValueError(f"Nonfinite predictions for {key}")
        values = binary_score_metrics(truth, scores, threshold)
        prior = phase4["validation_metrics"][key]
        actual = (round(values["auroc"], 3), round(100 * values["balanced_accuracy"], 1),
                  round(100 * values["recall"], 1), round(phase4["latency"][key]["p95_ms"], 1))
        if verify_reported and (actual != EXPECTED[key] or any(values[k] != prior[k] for k in values)):
            raise ValueError(f"Phase 4 evidence mismatch for {key}")
        records[key] = {
            "metrics": values, "threshold": threshold, "artifact": path.relative_to(project).as_posix(),
            "artifact_bytes": path.stat().st_size, "artifact_sha256": sha256(path),
            "preprocessing": state["preprocessing"], "manifest_sha256": state["manifest_sha256"],
            "seed": state["seed"], "training_or_fit_seconds": saved.get(
                "training_seconds", saved.get("reference_fit_seconds")),
            "duration_type": "reference fitting" if key in ANOMALY else "classifier training",
            "phase4_reported": actual, "phase4_p95_ms": phase4["latency"][key]["p95_ms"],
        }
        if key in ANOMALY:
            records[key].update({field: saved[field] for field in (
                "backbone", "backbone_sha256", "feature_layers", "scoring_config", "run_config",
                "shared_feature_seconds", "joint_fit_wall_seconds", "reference_sample_count")
                                  if field in saved})
            records[key].update({field: saved[field] for field in (
                "memory_bank_shape", "candidate_count", "embedding_dimensions", "spatial_grid")
                                  if field in saved})
        else:
            records[key].update(architecture=state["architecture"], pretrained_weights=state["pretrained_weights"],
                                pretrained_sha256=state.get("pretrained_sha256"),
                                training_config=state["training_config"],
                                training_sample_count=state["training_sample_count"])
    return truth, probabilities, records


def bootstrap(truth, scores, decisions, groups, *, draws=1000, seed=42):
    """Cluster bootstrap using a common draw for all models, preserving pairs."""
    if draws < 1 or not len(truth) == len(groups):
        raise ValueError("Invalid bootstrap population")
    _, cluster = np.unique(groups, return_inverse=True)
    count = int(cluster.max()) + 1
    rng = np.random.default_rng(seed)
    samples = {name: [] for name in scores}
    for _ in range(draws):
        picked = rng.integers(0, count, count)
        weights = np.bincount(picked, minlength=count)[cluster]
        positives = np.sum(weights[truth == 1])
        negatives = np.sum(weights[truth == 0])
        if not positives or not negatives:
            continue
        for model, values in scores.items():
            flags = decisions[model]
            tp = np.sum(weights[flags & (truth == 1)])
            fp = np.sum(weights[flags & (truth == 0)])
            recall, fpr = tp / positives, fp / negatives
            specificity = 1 - fpr
            precision = tp / (tp + fp) if tp + fp else 0
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
            samples[model].append(((tp + negatives - fp) / (positives + negatives),
                                   (recall + specificity) / 2, precision, recall, f1,
                                   specificity, roc_auc_score(truth, values, sample_weight=weights),
                                   average_precision_score(truth, values, sample_weight=weights),
                                   fpr, 1 - recall))
    samples = {model: np.asarray(values) for model, values in samples.items()}
    if not all(len(values) for values in samples.values()):
        raise ValueError("No bootstrap draw contained both classes")

    def interval(values):
        low, high = np.quantile(values, [.025, .975], axis=0).tolist()
        return {key: [lower, upper] for key, lower, upper in zip(METRICS, low, high, strict=True)}

    return {"method": "95% percentile cluster bootstrap, common draws across models",
            "seed": seed, "requested_draws": draws, "valid_draws": len(next(iter(samples.values()))),
            "groups": count, "intervals": {model: interval(values) for model, values in samples.items()},
            "paired_differences": {f"{a}_minus_{b}": interval(samples[a] - samples[b])
                                   for a, b in combinations(samples, 2)}}


def texture_metrics(validation, truth, scores, decisions):
    textures = sorted({row["texture"] for row in validation}, key=lambda key: int(key[1:]))
    by_texture = {}
    for texture in textures:
        selected = np.array([row["texture"] == texture for row in validation])
        labels = truth[selected]
        normal = int(np.sum(labels == 0))
        defective = int(np.sum(labels == 1))
        models = {}
        for name, predicted in decisions.items():
            flags = predicted[selected]
            errors = {"fp": int(np.sum(flags & (labels == 0))),
                      "fn": int(np.sum(~flags & (labels == 1)))}
            models[name] = dict(errors, accuracy=float(np.mean(flags == labels)),
                                false_positive_rate=errors["fp"] / normal if normal else None,
                                false_negative_rate=errors["fn"] / defective if defective else None,
                                auroc=float(roc_auc_score(labels, scores[name][selected])) if normal and defective else None)
        by_texture[texture] = {"normal": normal, "defective": defective, "models": models}
    return by_texture


def validation_rows(project):
    return load_manifest(project / "dataset/manifests/validation.csv", project, "validation")
