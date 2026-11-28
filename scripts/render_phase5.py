"""Render Phase 5 frozen validation comparisons and genuine failure examples."""
import csv
import json
import os
from pathlib import Path
import re
import sys

os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".venv/fabinspect-mpl"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from sklearn.metrics import ConfusionMatrixDisplay, precision_recall_curve, roc_curve
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.evaluation.baselines import validation_rows
from ai_engine.inference.anomaly import open_predictor, scalar_result
from ai_engine.inference.inspection import ANOMALY, MODELS
from ai_engine.training.supervised import atomic_json

COLORS = ("#356e9a", "#008078", "#ba5c35", "#70588d")


def main():
    root = Path.cwd()
    out = root / "results/metrics/phase5"
    graphs = root / "results/graphs"
    report = json.loads((out / "evaluation.json").read_text())
    validation = validation_rows(root)
    truth = np.array([row["binary_label"] == "defective" for row in validation], dtype=int)
    models = report["models"]
    display = {key: value[0] for key, value in MODELS.items()}
    torch.set_num_threads(6)
    plt.style.use("seaborn-v0_8-whitegrid")

    def save(fig, name):
        fig.savefig(graphs / f"phase5_{name}.png", dpi=145, bbox_inches="tight", facecolor="white")
        plt.close(fig)

    scores, flags = {}, {}
    for model, rec in models.items():
        phase = "phase4" if model in ANOMALY else "phase3"
        path = root / "results/metrics" / phase / f"{model}_predictions.csv"
        with path.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        if [row["sample_id"] for row in rows] != [row["sample_id"] for row in validation]:
            raise ValueError(f"Validation predictions are not aligned for {model}")
        field = "anomaly_score" if model in ANOMALY else "defective_probability"
        scores[model] = np.array([float(row[field]) for row in rows])
        flags[model] = scores[model] >= rec["threshold"]

    def bars(name, title, keys, labels, values, *, ylabel="Metric value", bounded=False):
        fig, ax = plt.subplots(figsize=(8.6, 4.3))
        x = np.arange(len(keys))
        for index, (model, color) in enumerate(zip(models, COLORS, strict=True)):
            ax.bar(x + (index - 1.5) * .2, [values(model, k) for k in keys], width=.19,
                   color=color, label=display[model])
        ax.set(title=title, ylabel=ylabel, xticks=x, xticklabels=labels)
        if bounded:
            ax.set_ylim(0, 1.04)
        ax.legend(ncol=4, loc="upper center", bbox_to_anchor=(.5, -.12))
        save(fig, name)

    metric = lambda model, key: models[model]["metrics"][key]
    bars("auroc", "Image-level validation AUROC", ["auroc"], ["AUROC"], metric, bounded=True)
    bars("accuracy", "Validation accuracy and balanced accuracy", ["accuracy", "balanced_accuracy"],
         ["Accuracy", "Balanced accuracy"], metric, bounded=True)
    bars("metrics", "Validation performance at frozen thresholds", ["precision", "recall", "f1"],
         ["Precision", "Recall", "F1"], metric, bounded=True)
    bars("errors", "False positives and false negatives", ["false_positive_rate", "false_negative_rate"],
         ["False positive rate", "False negative rate"], metric, bounded=True)
    bars("latency", "Single-image validation CPU latency", ["mean_ms", "p50_ms", "p95_ms"],
         ["Mean", "Median", "p95"], lambda m, k: models[m]["latency"][k], ylabel="Milliseconds")
    bars("artifact_sizes", "Frozen checkpoint size", ["artifact_bytes"], ["Checkpoint"],
         lambda m, k: models[m][k] / 1e6, ylabel="Decimal MB")

    for kind in ("roc", "precision_recall"):
        fig, ax = plt.subplots(figsize=(6.6, 4.7))
        for index, model in enumerate(models):
            if kind == "roc":
                x, y, _ = roc_curve(truth, scores[model])
                note = f"AUC {metric(model, 'auroc'):.3f}"
            else:
                y, x, _ = precision_recall_curve(truth, scores[model])
                note = f"AP {metric(model, 'average_precision'):.3f}"
            ax.plot(x, y, color=COLORS[index], label=f"{display[model]} | {note}")
        if kind == "roc":
            ax.plot([0, 1], [0, 1], "--", color="#777777")
            ax.set(title="Four-model validation ROC", xlabel="False positive rate", ylabel="True positive rate")
        else:
            ax.axhline(truth.mean(), color="#777777", linestyle="--")
            ax.set(title="Four-model validation precision and recall", xlabel="Recall", ylabel="Precision")
        ax.legend()
        save(fig, kind)

    fig, axes = plt.subplots(2, 2, figsize=(9, 8))
    for ax, model in zip(axes.flat, models, strict=True):
        ConfusionMatrixDisplay(np.array(metric(model, "confusion_matrix")),
                               display_labels=["Normal", "Defective"]).plot(
            ax=ax, cmap="Blues", colorbar=False, values_format="d")
        ax.set_title(display[model])
    fig.suptitle("Validation confusion matrices")
    fig.tight_layout()
    save(fig, "confusion")

    fig, axes = plt.subplots(2, 1, figsize=(12, 6.1), sharex=True)
    textures = report["textures"]
    for ax, key, title in zip(axes, ("false_positive_rate", "false_negative_rate"),
                              ("Normal images flagged", "Defects missed"), strict=True):
        for i, model in enumerate(models):
            values = [row["models"][model][key] for row in textures.values()]
            ax.plot(list(textures), [np.nan if val is None else val for val in values],
                    "o-", color=COLORS[i], label=display[model])
        ax.set(title=title, ylabel="Error rate", ylim=(-.04, 1.04))
    axes[0].legend(ncol=4)
    axes[-1].set_xlabel("Fabric texture (gaps indicate no validation defects)")
    fig.tight_layout()
    save(fig, "textures")

    fig, ax = plt.subplots(figsize=(8, 4.6))
    for i, model in enumerate(models):
        lo, hi = report["confidence"]["intervals"][model]["auroc"]
        point = metric(model, "auroc")
        ax.plot([lo, hi], [i, i], color=COLORS[i], linewidth=3)
        ax.scatter(point, i, color=COLORS[i], s=45, zorder=3)
    ax.set(title="Validation AUROC and grouped 95% intervals", xlabel="AUROC",
           yticks=range(len(models)), yticklabels=list(display.values()), xlim=(.65, 1.01))
    save(fig, "confidence")

    failure_analysis(root, out, validation, truth, flags, scores, display, save)
    print("Rendered 13 evaluation figures and analysed validation failures.", flush=True)


def failure_analysis(root, out, validation, truth, flags, scores, display, save):
    reported_extent = []
    for row, label in zip(validation, truth, strict=True):
        match = None
        if label:
            caption = (root / row["caption_path"]).read_text(encoding="utf-8-sig")
            match = re.search(r"\b(tiny|small|medium|large) extent\b", caption, re.I)
        reported_extent.append(match[1].lower() if match else None)

    failures = []
    size_totals = {}
    for model, prediction in flags.items():
        errors = np.flatnonzero(prediction != truth)
        failures.extend({"model": model, "sample_id": validation[i]["sample_id"],
                         "texture": validation[i]["texture"], "caption_extent": reported_extent[i],
                         "failure": "false_negative" if truth[i] else "false_positive",
                         "score": float(scores[model][i])} for i in errors)
        size_totals[model] = {}
        for extent in ("tiny", "small", "medium", "large", None):
            matching = [i for i in np.flatnonzero(truth) if reported_extent[i] == extent]
            size_totals[model][extent or "unparsed"] = {"count": len(matching),
                                                       "missed": int(np.count_nonzero(~prediction[matching]))}
    with (out / "failures.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, list(failures[0]))
        writer.writeheader()
        writer.writerows(failures)

    fig, axes = plt.subplots(2, 4, figsize=(12, 6), squeeze=False)
    for column, model in enumerate(flags):
        for row, (case, predicate) in enumerate((
            ("False positive", (truth == 0) & flags[model]),
            ("False negative", (truth == 1) & ~flags[model]),
        )):
            ax = axes[row, column]
            ax.axis("off")
            matches = np.flatnonzero(predicate).tolist()
            if row == 1:
                matches.sort(key=lambda index: reported_extent[index] not in {"tiny", "small"})
            if matches:
                index = matches[0]
                sample = validation[index]
                with Image.open(root / sample["image_path"]) as image:
                    ax.imshow(image.resize((280, 280)))
                extent = f" | reported {reported_extent[index]}" if reported_extent[index] else ""
                ax.set_title(f"{display[model]} | {case}\n{sample['sample_id']}{extent}", fontsize=9)
        fig.suptitle("Representative validation errors")
    fig.tight_layout()
    save(fig, "failures")

    normal_fp = np.flatnonzero((truth == 0) & (flags["padim"] | flags["patchcore"]))
    normal_correct = np.flatnonzero((truth == 0) & ~flags["padim"] & ~flags["patchcore"])
    anomaly_defects = np.flatnonzero((truth == 1) & (flags["padim"] | flags["patchcore"]))
    indices = [int(group[0]) for group in (normal_correct, normal_fp, anomaly_defects) if len(group)]
    fig, axes = plt.subplots(len(indices), 3, figsize=(8, len(indices) * 2.85), squeeze=False)
    predictors = {name: open_predictor(root / "checkpoints" / MODELS[name][1])
                  for name in ("patchcore", "padim")}
    localisation = []
    for row, index in enumerate(indices):
        sample = validation[index]
        source = root / sample["image_path"]
        with Image.open(source) as image:
            axes[row, 0].imshow(image)
        axes[row, 0].set_title(f"{sample['sample_id']} | {sample['binary_label']}", fontsize=9)
        for column, (name, predictor) in enumerate(predictors.items(), 1):
            prediction = predictor.predict(source)
            axes[row, column].imshow(prediction["overlay"])
            axes[row, column].set_title(f"{display[name]} | {prediction['predicted_class']}", fontsize=9)
            localisation.append(dict(sample_id=sample["sample_id"], label=int(truth[index]),
                                     **scalar_result(prediction)))
        for ax in axes[row]:
            ax.axis("off")
    fig.suptitle("Exploratory anomaly responses on identical validation images")
    fig.tight_layout()
    save(fig, "localisation")

    border = {}
    for name, predictor in predictors.items():
        false = np.flatnonzero((truth == 0) & flags[name])[:16]
        candidate_normals = np.flatnonzero((truth == 0) & ~flags[name]).tolist()
        chosen = []
        for index in false:
            match = next((i for i in candidate_normals
                          if validation[i]["texture"] == validation[index]["texture"]), None)
            if match is not None:
                chosen.append((int(index), match))
                candidate_normals.remove(match)
        pairs = []
        for fp, tn in chosen:
            entries = []
            for index in (fp, tn):
                part = validation[index]
                grid = predictor.predict(root / part["image_path"])["spatial_grid"]
                y, x = np.unravel_index(np.argmax(grid), grid.shape)
                margin = max(1, round(min(grid.shape) * .1))
                edge = min(y, x, grid.shape[0] - 1 - y, grid.shape[1] - 1 - x) < margin
                entries.append({"sample_id": part["sample_id"], "texture": part["texture"],
                                "peak_on_outer_band": bool(edge)})
            pairs.append({"false_positive": entries[0], "true_negative": entries[1]})
        border[name] = {"pairs": pairs, "pair_count": len(pairs),
                        "false_positive_border_peaks": sum(row["false_positive"]["peak_on_outer_band"] for row in pairs),
                        "true_negative_border_peaks": sum(row["true_negative"]["peak_on_outer_band"] for row in pairs)}
    atomic_json(out / "failure_analysis.json",
                {"caption_reported_extent": size_totals, "border_probe": border, "localisation": localisation,
                 "border_rule": "Raw map maxima in the outer 10% of grid, paired by texture. Convenience sample."})


if __name__ == "__main__":
    main()
