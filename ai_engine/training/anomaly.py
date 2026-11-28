"""Fit both exploratory anomaly models using a shared deterministic feature stream."""
import csv
from collections import defaultdict
import json
from pathlib import Path
import random
from time import perf_counter

import numpy as np
import torch

from ai_engine.data.preprocessing import Transform, load_manifest
from ai_engine.evaluation.binary import binary_score_metrics, select_threshold
from ai_engine.models.anomaly import (GaussianMoments, SpatialBackbone, coreset,
                                     padim_embeddings, patch_embeddings, score_maps)
from ai_engine.models.supervised import WEIGHTS
from ai_engine.training.supervised import (FabricDataset, atomic_json, loader,
                                           save_checkpoint, sha256)

MODELS = ("patchcore", "padim")
BACKBONE_DIGEST = "f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec"


def development_data(project, config, smoke):
    folder = project / "dataset/manifests"
    reference_path = folder / "anomaly_train.csv"
    validation_path = folder / "validation.csv"
    reference = load_manifest(reference_path, project, "train")
    check_reference(reference)
    validation = load_manifest(validation_path, project, "validation")
    limit = 16 if smoke else config["reference_limit"]
    if limit is not None and limit < len(reference):
        if limit < 2:
            raise ValueError("Reference needs at least two normal images")
        cohorts = defaultdict(list)
        for row in reference:
            cohorts[row["texture"]].append(row)
        rng = random.Random(config["seed"])
        ordered = [cohorts[texture] for texture in sorted(cohorts, key=lambda key: int(key[1:]))]
        for cohort in ordered:
            rng.shuffle(cohort)
        reference = [group[i] for i in range(max(map(len, ordered))) for group in ordered
                     if i < len(group)][:limit]
    if smoke:
        validation = [row for label in ("normal", "defective")
                      for row in [item for item in validation if item["binary_label"] == label][:8]]
    hashes = {"normal_reference": sha256(reference_path), "validation": sha256(validation_path)}
    return reference, validation, hashes


def check_reference(rows):
    if len(rows) < 2 or any(row["partition"] != "train" or row["binary_label"] != "normal"
                            for row in rows):
        raise ValueError("Reference fitting requires normal training images only")


@torch.inference_mode()
def fit(backbone, batches, count, config):
    candidates, candidate_positions = [], []
    padim = GaussianMoments()
    rng = torch.Generator().manual_seed(config["seed"])
    indices = torch.randperm(448, generator=rng)[:config["padim"]["embedding_dims"]].sort().values
    if len(indices) != config["padim"]["embedding_dims"] or not len(indices):
        raise ValueError("PaDiM requires 1 to 448 feature dimensions")
    durations = dict(shared=0.0, patchcore=0.0, padim=0.0)
    sampled = config["patchcore"]["candidates_per_image"]
    start = perf_counter()
    ready = start
    for batch, (images, labels) in enumerate(batches, 1):
        if labels.ne(0).any():
            raise ValueError("Defective images cannot enter the normal reference")
        features = backbone(images)
        stamp = perf_counter()
        durations["shared"] += stamp - ready
        embedded = patch_embeddings(features).flatten(1, 2)
        if not 0 < sampled <= embedded.shape[1]:
            raise ValueError("Invalid PatchCore candidates per image")
        positions = torch.rand((len(images), embedded.shape[1]), generator=rng).topk(sampled).indices
        candidate_positions.append(positions)
        candidates.append(embedded.gather(1, positions.unsqueeze(-1).expand(-1, -1, embedded.shape[-1]))
                          .flatten(0, 1))
        durations["patchcore"] += perf_counter() - stamp
        stamp = perf_counter()
        padim.update(padim_embeddings(features, indices))
        durations["padim"] += perf_counter() - stamp
        if batch == 1 or batch % 50 == 0:
            elapsed = perf_counter() - start
            print(f"Reference batch {batch}/{len(batches)}: {elapsed:.2f}s elapsed, "
                  f"{elapsed*len(batches)/batch:.1f}s projected", flush=True)
        ready = perf_counter()
    if padim.count != count:
        raise ValueError("Reference sample count changed during fitting")
    started = perf_counter()
    all_candidates = torch.cat(candidates)
    settings = config["patchcore"]
    bank, selected = coreset(all_candidates, min(settings["coreset_size"], len(all_candidates)),
                             settings["projection_dim"], config["seed"])
    durations["patchcore"] += perf_counter() - started
    started = perf_counter()
    mean, cholesky = padim.finalize(config["padim"]["regularisation"])
    durations["padim"] += perf_counter() - started
    return {
        "patchcore": {"bank": bank, "selected_indices": selected, "candidate_count": len(all_candidates),
                      "candidate_positions": torch.cat(candidate_positions)},
        "padim": {"dimensions": indices, "mean": mean, "cholesky": cholesky, "grid": padim.shape},
    }, durations


@torch.inference_mode()
def validate(backbone, batches, fitted, config):
    scores = {key: [] for key in MODELS}
    labels = []
    for batch, (images, truth) in enumerate(batches, 1):
        features = backbone(images)
        labels.extend(truth.int().tolist())
        for key in MODELS:
            started = perf_counter()
            values, _ = score_maps(key, features, fitted[key], config[key])
            if not torch.isfinite(values).all():
                raise ValueError(f"Nonfinite {key} validation scores")
            scores[key].extend(values.tolist())
            if batch == 1:
                print(f"{key} first scoring batch ({len(images)} images): {perf_counter()-started:.3f}s",
                      flush=True)
        if batch % 20 == 0:
            print(f"Validation batch {batch}/{len(batches)}", flush=True)
    return labels, scores


def run(project, config, smoke=False):
    torch.set_num_threads(config["threads"])
    torch.manual_seed(config["seed"])
    weight = project / ".venv/fabinspect-torch/checkpoints" / WEIGHTS.url.rsplit("/", 1)[1]
    if sha256(weight) != BACKBONE_DIGEST:
        raise ValueError("Official ImageNet ResNet18 weights failed SHA-256 verification")
    backbone = SpatialBackbone(torch.load(weight, map_location="cpu", weights_only=True))
    reference, validation, hashes = development_data(project, config, smoke)
    transform = Transform.from_config(project / "configs/phase2.json")
    fitting = loader(FabricDataset(project, reference, transform, partition="train"), config)
    validation_batches = loader(FabricDataset(project, validation, transform, partition="validation"), config)
    if smoke:
        config = {**config, "patchcore": {**config["patchcore"], "coreset_size": 32}}
    print(f"{len(reference)} normal reference images and {len(validation)} validation images", flush=True)
    fitting_start = perf_counter()
    fitted, durations = fit(backbone, fitting, len(reference), config)
    fitting_wall = perf_counter() - fitting_start
    print(f"Fitted both models in {fitting_wall:.1f}s", flush=True)
    labels, scores = validate(backbone, validation_batches, fitted, config)
    if smoke:
        print("Smoke fitting and scoring succeeded", flush=True)
        return

    out = project / "results/metrics/phase4"
    out.mkdir(exist_ok=True)
    reference_ids = [row["sample_id"] for row in reference]
    atomic_json(out / "reference_samples.json", reference_ids)
    for key in MODELS:
        threshold = select_threshold(labels, scores[key], preferred=None)
        metrics = binary_score_metrics(labels, scores[key], threshold)
        path = project / "checkpoints" / f"{key}_baseline.pth"
        metadata = {
            "format_version": 1, "anomaly_model": key, "backbone": "resnet18_imagenet1k_v1_layer3",
            "backbone_sha256": BACKBONE_DIGEST, "backbone_url": WEIGHTS.url,
            "feature_layers": ["layer2", "layer3"] if key == "patchcore" else ["layer1", "layer2", "layer3"],
            "preprocessing": vars(transform), "scoring_config": config[key], "run_config": config,
            "decision_threshold": threshold, "reference_sample_count": len(reference),
            "reference_samples": reference_ids, "manifest_sha256": hashes,
            "validation_metrics": metrics, "validation_samples": len(validation),
            "seed": config["seed"], "reference_fit_seconds": durations["shared"] + durations[key],
            "shared_feature_seconds": durations["shared"], "joint_fit_wall_seconds": fitting_wall,
            "display_range": [0.0, float(np.quantile(scores[key], 0.99))],
        }
        parameters = fitted[key]
        if key == "patchcore":
            metadata["memory_bank_shape"] = list(parameters["bank"].shape)
            metadata["candidate_count"] = parameters["candidate_count"]
        else:
            metadata["embedding_dimensions"] = parameters["dimensions"].tolist()
            metadata["spatial_grid"] = list(parameters["grid"])
        save_checkpoint(path, dict(metadata, backbone_weights=backbone.state_dict(), parameters=parameters))
        atomic_json(out / f"{key}.json", dict(metadata, artifact_bytes=path.stat().st_size))
        with (out / f"{key}_predictions.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(("sample_id", "image_path", "texture", "label", "anomaly_score"))
            for row, label, score in zip(validation, labels, scores[key], strict=True):
                writer.writerow((row["sample_id"], row["image_path"], row["texture"], label, score))
        print(json.dumps(dict(model=key, threshold=threshold, metrics=metrics)), flush=True)
