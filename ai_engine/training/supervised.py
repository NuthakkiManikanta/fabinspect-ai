"""Reproducible supervised training over the fixed development manifests."""
import csv
from collections import defaultdict
from hashlib import file_digest, sha256 as hash_bytes
import json
from pathlib import Path
import random
from time import perf_counter

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, Dataset, TensorDataset

from ai_engine.data.preprocessing import LABELS, Transform, load_manifest
from ai_engine.data.supervised import TensorTransform
from ai_engine.evaluation.binary import select_threshold, validation_metrics
from ai_engine.models.supervised import WEIGHTS, build_model


class FabricDataset(Dataset):
    def __init__(self, project, rows, transform, *, partition, augment=False, seed=42, epoch=0):
        self.project = project
        self.rows = rows
        self.transform = TensorTransform(transform)
        self.partition = partition
        self.augment = augment
        self.seed = seed
        self.epoch = epoch

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        rng = random.Random(f"{self.seed}:{self.epoch}:{row['sample_id']}") if self.augment else None
        tensor = self.transform(self.project / row["image_path"], partition=self.partition, rng=rng)
        return tensor, float(LABELS[row["binary_label"]])


def sha256(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def atomic_json(path, payload):
    staging = path.with_suffix(".tmp")
    staging.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    staging.replace(path)


def save_checkpoint(path, state):
    staging = path.with_suffix(".tmp")
    torch.save(state, staging)
    staging.replace(path)


def load_checkpoint(path, *, device="cpu", state=None):
    if state is None:
        state = torch.load(path, map_location=device, weights_only=True)
    if state.get("format_version") != 1 or state.get("classes") != LABELS:
        raise ValueError("Unrecognised supervised checkpoint")
    model = build_model(state["architecture"], pretrained=False,
                        fine_tune=state["training_config"].get("fine_tune", False))
    model.load_state_dict(state["weights"], strict=True)
    model.to(device).eval()
    return model, state


def select_training_rows(rows, limit, seed):
    if limit is None or limit >= len(rows):
        return rows
    if limit < 2:
        raise ValueError("Training subset requires at least two samples")
    # Keep every defect when there is room, then allocate normal samples round-robin by texture.
    cohorts = {"defective": defaultdict(list), "normal": defaultdict(list)}
    for row in rows:
        cohorts[row["binary_label"]][row["texture"]].append(row)
    rng = random.Random(seed)

    def interleaved(by_texture):
        ordered = [by_texture[key] for key in sorted(by_texture)]
        for cohort in ordered:
            rng.shuffle(cohort)
        return [cohort[index] for index in range(max(map(len, ordered), default=0))
                for cohort in ordered if index < len(cohort)]

    defects = interleaved(cohorts["defective"])
    normals = interleaved(cohorts["normal"])
    required_normal = min(len(cohorts["normal"]), limit // 2)
    defect_count = min(len(defects), max(limit - len(normals), limit - required_normal))
    chosen = defects[:defect_count] + normals[:limit - defect_count]
    return sorted(chosen, key=lambda row: row["sample_id"])


def development_rows(project, limit, seed, smoke):
    folder = project / "dataset/manifests"
    paths = {split: folder / f"{split}.csv" for split in ("train", "validation")}
    train = load_manifest(paths["train"], project, "train")
    validation = load_manifest(paths["validation"], project, "validation")
    train = select_training_rows(train, min(limit or 32, 32) if smoke else limit, seed)
    if smoke:
        validation = select_training_rows(validation, 32, seed)
    return train, validation, {split: sha256(path) for split, path in paths.items()}


def loader(dataset, cfg, *, shuffle=False, seed=42):
    return DataLoader(dataset, batch_size=cfg["batch_size"], num_workers=cfg["workers"],
                      shuffle=shuffle, generator=torch.Generator().manual_seed(seed))


@torch.no_grad()
def extract_features(model, dataset, cfg, device, label):
    start = perf_counter()
    features, labels = [], []
    for index, (images, truth) in enumerate(loader(dataset, cfg)):
        features.append(model.backbone(images.to(device)).cpu())
        labels.append(truth)
        if index == 0 or (index + 1) % 50 == 0:
            elapsed = perf_counter() - start
            projected = elapsed * len(dataset) / min(len(dataset), (index + 1) * cfg["batch_size"])
            print(f"{label} features batch {index + 1}: {elapsed:.1f}s elapsed, {projected:.1f}s projected", flush=True)
    return TensorDataset(torch.cat(features), torch.cat(labels))


def run_epoch(model, batches, criterion, device, *, features=False, optimizer=None):
    training = optimizer is not None
    model.train(training)
    total_loss, correct, samples = 0.0, 0, 0
    truth, scores = [], []
    start = perf_counter()
    for index, (inputs, labels) in enumerate(batches):
        inputs = inputs.to(device)
        labels = labels.to(device=device, dtype=torch.float32)
        with torch.set_grad_enabled(training):
            logits = model.head(inputs).squeeze(1) if features else model(inputs)
            loss = criterion(logits, labels)
            if training:
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                optimizer.step()
        total_loss += loss.item() * len(labels)
        correct += int(((logits.detach() >= 0) == labels.bool()).sum())
        samples += len(labels)
        if not training:
            truth.extend(labels.int().cpu().tolist())
            scores.extend(logits.sigmoid().cpu().tolist())
        elif index == 0:
            elapsed = perf_counter() - start
            print(f"First training batch: {elapsed:.2f}s, projected epoch {elapsed * len(batches):.1f}s", flush=True)
    return total_loss / samples, correct / samples, truth, scores


def train(project, name, config, *, resume=False, smoke=False):
    cfg = {key: value for key, value in config.items() if key not in {"cnn", "resnet18"}}
    cfg.update(config[name])
    if smoke:
        cfg["epochs"] = 1
    device = torch.device(cfg["device"])
    torch.set_num_threads(cfg["threads"])
    torch.manual_seed(cfg["seed"])
    random.seed(cfg["seed"])
    np.random.seed(cfg["seed"])
    if device.type == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA was selected but is unavailable")
    torch.hub.set_dir(str(project / ".venv/fabinspect-torch"))
    transform = Transform.from_config(project / "configs/phase2.json")
    preprocessing = {key: list(value) if isinstance(value, tuple) else value
                     for key, value in vars(transform).items()}
    train_rows, validation_rows, manifests = development_rows(
        project, cfg["train_limit"], cfg["seed"], smoke)
    samples = len(train_rows)
    positives = sum(row["binary_label"] == "defective" for row in train_rows)
    if not 0 < positives < samples:
        raise ValueError("Training needs both classes")
    pos_weight = (samples - positives) / positives
    criterion = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(pos_weight, device=device))
    features = name == "resnet18" and cfg.get("cache_features", False)
    if features and (cfg.get("fine_tune") or cfg["augment"]):
        raise ValueError("Frozen feature caching requires a frozen backbone and deterministic inputs")
    checkpoint_dir = project / ("checkpoints/smoke" if smoke else "checkpoints")
    metrics_dir = project / ("results/metrics/phase3/smoke" if smoke else "results/metrics/phase3")
    for directory in (checkpoint_dir, metrics_dir):
        directory.mkdir(parents=True, exist_ok=True)
    best_path = checkpoint_dir / f"{name}_best.pth"
    last_path = checkpoint_dir / f"{name}_last.pth"
    weight_digest = None
    if name == "resnet18":
        weight_path = Path(torch.hub.get_dir()) / "checkpoints" / WEIGHTS.url.rsplit("/", 1)[1]
        if not weight_path.is_file() and not resume:
            WEIGHTS.get_state_dict(progress=True, check_hash=True)
        if weight_path.is_file():
            weight_digest = sha256(weight_path)
            if weight_digest != "f37072fd47e89c5e827621c5baffa7500819f7896bbacec160b1a16c560e07ec":
                raise ValueError("Official ResNet18 pretrained checksum mismatch")
    model = build_model(name, pretrained=not resume, fine_tune=cfg.get("fine_tune", False)).to(device)
    trainable = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(trainable, lr=cfg["learning_rate"])
    metadata = {
        "format_version": 1, "architecture": name, "preprocessing": preprocessing,
        "training_config": cfg, "classes": LABELS, "training_sample_count": samples,
        "training_positive_count": positives, "positive_loss_weight": pos_weight,
        "manifest_sha256": manifests, "seed": cfg["seed"],
        "training_ids_sha256": hash_bytes("\n".join(
            row["sample_id"] for row in train_rows).encode()).hexdigest(),
        "total_parameters": sum(p.numel() for p in model.parameters()),
        "trainable_parameters": sum(p.numel() for p in trainable),
        "pretrained_weights": WEIGHTS.url if name == "resnet18" else None, "smoke": smoke,
    }
    if name == "resnet18":
        metadata["pretrained_sha256"] = weight_digest
    history, best_auc, stale, initial, elapsed_before = [], -1.0, 0, 0, 0.0
    if resume:
        previous = torch.load(last_path, map_location=device, weights_only=True)
        for key in ("architecture", "manifest_sha256", "preprocessing", "training_ids_sha256", "seed"):
            if previous[key] != metadata[key]:
                raise ValueError(f"Resume mismatch: {key}")
        comparable = {k: v for k, v in cfg.items() if k != "epochs"}
        if comparable != {k: v for k, v in previous["training_config"].items() if k != "epochs"}:
            raise ValueError("Resume configuration differs from saved run")
        model.load_state_dict(previous["weights"])
        optimizer.load_state_dict(previous["optimizer"])
        history, best_auc, stale = previous["history"], previous["best_auc"], previous["stale"]
        initial, elapsed_before = previous["completed_epochs"], previous["training_seconds"]
        torch.set_rng_state(previous["rng_state"].cpu())
        if device.type == "cuda":
            torch.cuda.set_rng_state(previous["cuda_rng_state"].cpu(), device)
        if name == "resnet18":
            metadata["pretrained_sha256"] = previous["pretrained_sha256"]

    print(f"{name}: {samples} training ({positives} defective), {len(validation_rows)} validation, {device}", flush=True)
    start = perf_counter()
    train_set = FabricDataset(project, train_rows, transform, partition="train",
                              augment=cfg["augment"], seed=cfg["seed"])
    validation_set = FabricDataset(project, validation_rows, transform, partition="validation")
    if features:
        model.eval()
        train_set = extract_features(model, train_set, cfg, device, "Training")
        validation_set = extract_features(model, validation_set, cfg, device, "Validation")
    validation_loader = loader(validation_set, cfg)
    for epoch in range(initial + 1, cfg["epochs"] + 1):
        epoch_start = perf_counter()
        if isinstance(train_set, FabricDataset):
            train_set.epoch = epoch
        training_loader = loader(train_set, cfg, shuffle=True, seed=cfg["seed"] + epoch)
        loss, accuracy, _, _ = run_epoch(model, training_loader, criterion, device,
                                         features=features, optimizer=optimizer)
        val_loss, _, labels, probabilities = run_epoch(model, validation_loader, criterion, device,
                                                       features=features)
        epoch_metrics = validation_metrics(labels, probabilities)
        epoch_info = dict(epoch=epoch, train_loss=loss, train_accuracy=accuracy,
                          validation_loss=val_loss, validation=epoch_metrics,
                          seconds=perf_counter() - epoch_start)
        history.append(epoch_info)
        print(json.dumps(epoch_info), flush=True)
        threshold = select_threshold(labels, probabilities)
        current = dict(metadata, weights=model.state_dict(), completed_epochs=epoch,
                       decision_threshold=threshold, validation_metrics=validation_metrics(
                           labels, probabilities, threshold))
        auc = epoch_metrics["auroc"]
        if auc > best_auc:
            best_auc, stale = auc, 0
            save_checkpoint(best_path, current)
            with (metrics_dir / f"{name}_predictions.csv").open("w", newline="", encoding="utf-8") as stream:
                writer = csv.writer(stream)
                writer.writerow(("sample_id", "image_path", "texture", "label", "defective_probability"))
                for row, label, score in zip(validation_rows, labels, probabilities, strict=True):
                    writer.writerow((row["sample_id"], row["image_path"], row["texture"], label, score))
        else:
            stale += 1
        elapsed = elapsed_before + perf_counter() - start
        save_checkpoint(last_path, dict(current, optimizer=optimizer.state_dict(), history=history,
                                       best_auc=best_auc, stale=stale, rng_state=torch.get_rng_state(),
                                       cuda_rng_state=torch.cuda.get_rng_state(device) if device.type == "cuda" else None,
                                       training_seconds=elapsed))
        best = torch.load(best_path, map_location="cpu", weights_only=True)
        metrics = dict(metadata, history=history, completed_epochs=epoch,
                       best_epoch=best["completed_epochs"], threshold=best["decision_threshold"],
                       validation=best["validation_metrics"], training_seconds=elapsed,
                       checkpoint_bytes=best_path.stat().st_size, validation_samples=len(validation_rows))
        atomic_json(metrics_dir / f"{name}.json", metrics)
        if stale >= cfg["patience"]:
            break
    return best_path
