"""Train the Phase 9 frozen ImageNet feature classifier on development images."""
from collections import Counter, defaultdict
from hashlib import file_digest
import json
import random
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
import torch
from torch import nn

from ai_engine.inference.defect_type import CHECKPOINT, CLASSES, PREPROCESS, VERSION, backbone, preprocess
from scripts.phase9_data import EVIDENCE, ROOT, audit

SEED = 42


@torch.inference_mode()
def embed(rows, model, augment=False, crop=False):
    transform = preprocess(augment)
    vectors = []
    for start in range(0, len(rows), 16):
        pixels = []
        for row in rows[start:start + 16]:
            with Image.open(ROOT / row["image_path"]) as source:
                im = source.convert("RGB")
            if crop:
                with Image.open(ROOT / row["mask_path"]) as mask:
                    box = mask.getchannel(0).point(lambda value: 255 if value >= 240 else 0).getbbox()
                if box:
                    l, t, r, b = box
                    margin = 64
                    im = im.crop((max(0, l-margin), max(0, t-margin), min(im.width, r+margin), min(im.height, b+margin)))
            pixels.append(transform(im))
        vectors.append(model(torch.stack(pixels)))
    return torch.cat(vectors).clone()


def metrics(y, prediction):
    labels = list(range(len(CLASSES)))
    result = classification_report(y, prediction, labels=labels, target_names=CLASSES,
                                   output_dict=True, zero_division=0)
    result["accuracy"] = float(accuracy_score(y, prediction))
    result["balanced_accuracy"] = result["macro avg"]["recall"]
    result["confusion_matrix"] = confusion_matrix(y, prediction, labels=labels).tolist()
    return result


def threshold_for(prob, correct):
    # Require at least 12 accepted examples and 80% observed accuracy on development validation.
    allowed = [float(t) for t in sorted(set(prob)) if (prob >= t).sum() >= 12 and correct[prob >= t].mean() >= .8]
    return min(allowed, default=None)


def chart(log, report):
    figures = ROOT / "results/graphs"
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for ax, metric in zip(axes, ("loss", "accuracy")):
        for split in ("train", "validation"):
            ax.plot([row["epoch"] for row in log], [row[split+"_"+metric] for row in log], label=split)
        ax.set(xlabel="Epoch", ylabel=metric.title())
        ax.legend()
    fig.tight_layout()
    fig.savefig(figures / "phase9_training.png", dpi=150)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(9, 7))
    matrix = np.asarray(report["confusion_matrix"])
    ax.imshow(matrix, cmap="Blues")
    ax.set(xticks=range(8), yticks=range(8), xticklabels=CLASSES, yticklabels=CLASSES,
           xlabel="Predicted class", ylabel="Provisional caption label")
    ax.tick_params(axis="x", labelrotation=35)
    for (y, x), value in np.ndenumerate(matrix):
        ax.text(x, y, value, ha="center", va="center", color="white" if value > matrix.max()/2 else "black")
    fig.tight_layout()
    fig.savefig(figures / "phase9_confusion.png", dpi=150)
    plt.close(fig)


def main():
    if CHECKPOINT.exists():
        raise FileExistsError(CHECKPOINT)
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    torch.set_num_threads(4)
    torch.use_deterministic_algorithms(True)
    train, val = audit()
    if {r["target"] for r in train} != set(CLASSES):
        raise ValueError("All eight classes must remain after leakage exclusions")
    pretrained = ROOT / ".venv/fabinspect-torch/checkpoints/resnet18-f37072fd.pth"
    with pretrained.open("rb") as handle:
        digest = file_digest(handle, "sha256").hexdigest()
    if not digest.startswith("f37072fd"):
        raise ValueError("Invalid ImageNet weights")
    model = backbone()
    weights = torch.load(pretrained, map_location="cpu", weights_only=True)
    weights.pop("fc.weight")
    weights.pop("fc.bias")
    model.load_state_dict(weights, strict=True)
    start = perf_counter()
    print("Extracting ImageNet features", flush=True)
    x = torch.cat([embed(train, model), embed(train, model, augment=True)])
    v = embed(val, model)
    y = torch.tensor([CLASSES.index(r["target"]) for r in train]).repeat(2)
    vy = torch.tensor([CLASSES.index(r["target"]) for r in val])
    head = nn.Linear(512, len(CLASSES))
    optimizer = torch.optim.AdamW(head.parameters(), lr=.003)
    class_counts = torch.bincount(y)
    weights = (class_counts.float().mean() / class_counts).sqrt()
    objective = nn.CrossEntropyLoss(weight=weights)
    log = []
    best = None
    best_rank = (-1., -float("inf"))
    for epoch in range(1, 61):
        for indexes in torch.randperm(len(x)).split(32):
            optimizer.zero_grad(set_to_none=True)
            loss = objective(head(x[indexes]), y[indexes])
            loss.backward()
            optimizer.step()
        with torch.no_grad():
            a, b = head(x), head(v)
            scores = metrics(vy, b.argmax(1))
            row = {"epoch": epoch, "train_loss": float(objective(a, y)), "train_accuracy": float((a.argmax(1)==y).float().mean()),
                   "validation_loss": float(nn.functional.cross_entropy(b, vy)),
                   "validation_accuracy": scores["accuracy"], "validation_macro_f1": scores["macro avg"]["f1-score"]}
        log.append(row)
        rank = (row["validation_macro_f1"], -row["validation_loss"])
        if rank > best_rank:
            best_rank = rank
            best = {key: value.clone() for key, value in head.state_dict().items()}
            best_epoch = epoch
        if epoch - best_epoch >= 10:
            break
    duration = perf_counter() - start
    head.load_state_dict(best)
    with torch.inference_mode():
        probability = head(v).softmax(1)
        max_score, prediction = probability.max(1)
        score, pred, truth = max_score.numpy(), prediction.numpy(), vy.numpy()
        crop_pred = head(embed(val, model, crop=True)).argmax(1).numpy()
    report = metrics(truth, pred)
    frequencies = Counter(y.tolist())
    majority = frequencies.most_common(1)[0][0]
    by_texture = defaultdict(Counter)
    for row in train:
        by_texture[row["texture"]][CLASSES.index(row["target"])] += 1
    texture = [by_texture[r["texture"]].most_common(1)[0][0] if by_texture[r["texture"]] else majority for r in val]
    threshold = threshold_for(score, pred == truth)
    accepted = score >= threshold if threshold is not None else np.zeros(len(val), dtype=bool)
    with CHECKPOINT.open("xb") as stream:
        torch.save({"version": VERSION, "classes": list(CLASSES), "threshold": threshold,
                    "preprocess": PREPROCESS, "backbone": model.state_dict(), "head": best, "pretrained_sha256": digest}, stream)
    from ai_engine.inference.defect_type import Predictor
    predictor = Predictor()
    times = [predictor.predict((ROOT / row["image_path"]).read_bytes())["inference_seconds"] for row in val]
    swapped = np.where(truth == 3, 4, np.where(truth == 4, 3, truth))
    result = {"seed": SEED, "threads": 4, "epochs": log, "best_epoch": best_epoch, "combined_extraction_and_training_seconds": duration,
              "imagenet_backbone_sha256": digest, "training_class_weights": dict(zip(CLASSES, weights.tolist())),
              "validation": report, "majority_class": CLASSES[majority],
              "majority": metrics(truth, [majority]*len(val)), "texture_only": metrics(truth, texture),
              "mask_crop_diagnostic": metrics(truth, crop_pred),
              "swapped_wrong_draw_broken_warp_sensitivity": metrics(swapped, pred),
              "abstention": {"threshold": threshold, "rule": "Highest coverage with at least 12 examples and >=80% observed development accuracy",
                             "accepted": int(accepted.sum()), "coverage": float(accepted.mean()),
                             "accepted_accuracy": float((pred[accepted]==truth[accepted]).mean()) if accepted.any() else None},
              "end_to_end_cpu_ms": {"median": float(np.median(times)*1000), "p95": float(np.percentile(times,95)*1000)},
              "predictions": [{"sample_id": row["sample_id"], "image_path": row["image_path"], "caption_path": row["caption_path"],
                               "provisional_target": row["target"], "top_candidate": CLASSES[p], "score": float(s),
                               "status": "CLASSIFIED" if ok else "UNKNOWN"} for row,p,s,ok in zip(val,pred,score,accepted)]}
    (EVIDENCE / "phase9-training.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    chart(log, report)
    print(f"Best epoch {best_epoch}. Validation accuracy {report['accuracy']:.4f}. Macro F1 {report['macro avg']['f1-score']:.4f}.", flush=True)


if __name__ == "__main__":
    main()
