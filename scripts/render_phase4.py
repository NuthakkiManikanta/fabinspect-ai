"""Render Phase 4 validation evidence and benchmark identical single-image workloads."""
import csv
import json
import os
from pathlib import Path
import sys

os.environ.setdefault("MPLCONFIGDIR", str(Path.cwd() / ".venv/fabinspect-mpl"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import ConfusionMatrixDisplay, precision_recall_curve, roc_curve
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.inference.anomaly import AnomalyPredictor, open_predictor, scalar_result
from ai_engine.training.supervised import atomic_json

DISPLAY = {"patchcore": "PatchCore", "padim": "PaDiM", "cnn": "CNN", "resnet18": "ResNet18"}
COLORS = ("#1d6597", "#bb552b", "#496b47", "#766394")


def main():
    root = Path.cwd()
    directory = root / "results/metrics/phase4"
    graphs = root / "results/graphs"
    config = json.loads((root / "configs/phase4.json").read_text())
    torch.set_num_threads(config["threads"])
    plt.style.use("seaborn-v0_8-whitegrid")
    anomaly = ("patchcore", "padim")
    results = {}
    frames = {}
    for name in DISPLAY:
        phase = "phase4" if name in anomaly else "phase3"
        results[name] = json.loads((directory.parent / phase / f"{name}.json").read_text())
        with (directory.parent / phase / f"{name}_predictions.csv").open(newline="") as stream:
            frames[name] = list(csv.DictReader(stream))

    rows = frames["patchcore"]
    ids = [row["sample_id"] for row in rows]
    for model_rows in frames.values():
        if [row["sample_id"] for row in model_rows] != ids:
            raise ValueError("Models must share identical validation evidence")
    labels = np.array([int(row["label"]) for row in rows])
    scores = {name: np.array([float(row["anomaly_score"]) for row in frames[name]]) for name in anomaly}
    metrics = {name: (record["validation_metrics"] if name in anomaly else record["validation"])
               for name, record in results.items()}

    def save(figure, suffix):
        figure.savefig(graphs / f"phase4_{suffix}.png", dpi=145, bbox_inches="tight", facecolor="white")
        plt.close(figure)

    for name in anomaly:
        fig, ax = plt.subplots(figsize=(5.1, 4.3))
        ConfusionMatrixDisplay(np.asarray(metrics[name]["confusion_matrix"]),
                               display_labels=["Normal", "Defective"]).plot(
                                   ax=ax, cmap="Blues", colorbar=False, values_format="d")
        ax.set_title(f"{DISPLAY[name]} validation confusion matrix")
        save(fig, f"{name}_confusion")

    for kind in ("roc", "precision_recall"):
        fig, ax = plt.subplots(figsize=(6.3, 4.5))
        for index, name in enumerate(anomaly):
            if kind == "roc":
                x, y, _ = roc_curve(labels, scores[name])
                annotation = f'AUROC {metrics[name]["auroc"]:.3f}'
            else:
                y, x, _ = precision_recall_curve(labels, scores[name])
                annotation = f'AP {metrics[name]["average_precision"]:.3f}'
            ax.plot(x, y, color=COLORS[index], label=f"{DISPLAY[name]} ({annotation})")
        if kind == "roc":
            ax.plot([0, 1], [0, 1], "--", color="gray", label="Chance")
            ax.set(title="Validation anomaly ROC", xlabel="False positive rate", ylabel="True positive rate")
        else:
            ax.axhline(labels.mean(), linestyle="--", color="gray", label="Defect prevalence")
            ax.set(title="Validation anomaly precision and recall", xlabel="Recall", ylabel="Precision")
        ax.legend()
        save(fig, kind)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.1))
    for ax, name in zip(axes, anomaly, strict=True):
        bins = np.linspace(scores[name].min(), scores[name].max(), 27)
        for class_id, title in enumerate(("Normal", "Defective")):
            ax.hist(scores[name][labels == class_id], bins=bins, density=True, alpha=.56,
                    color=COLORS[class_id], label=title)
        threshold = results[name]["decision_threshold"]
        ax.axvline(threshold, color="#25313b", linestyle="--", label=f"Threshold {threshold:.3f}")
        ax.set(title=DISPLAY[name], xlabel="Raw anomaly score", ylabel="Density")
        ax.legend()
    fig.suptitle("Normal and defective validation scores")
    fig.tight_layout()
    save(fig, "score_distributions")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.1))
    for ax, name in zip(axes, anomaly, strict=True):
        fpr, tpr, thresholds = roc_curve(labels, scores[name], drop_intermediate=False)
        ax.plot(thresholds[1:], (1 - fpr[1:] + tpr[1:]) / 2, color=COLORS[0])
        ax.axvline(results[name]["decision_threshold"], color=COLORS[1], linestyle="--")
        ax.set(title=DISPLAY[name], xlabel="Raw decision threshold", ylabel="Balanced accuracy", ylim=(0.45, 1))
    fig.suptitle("Validation operating points")
    fig.tight_layout()
    save(fig, "thresholds")

    keys = ("auroc", "average_precision", "balanced_accuracy", "recall", "f1")
    x = np.arange(len(keys))
    fig, ax = plt.subplots(figsize=(9.6, 4.5))
    for i, name in enumerate(DISPLAY):
        ax.bar(x + (i - 1.5) * .2, [metrics[name][key] for key in keys], width=.19,
               color=COLORS[i], label=DISPLAY[name])
    ax.set(title="Four-model exploratory validation comparison", ylabel="Metric value",
           ylim=(0, 1.05), xticks=x, xticklabels=["AUROC", "Avg. precision", "Balanced acc.", "Recall", "F1"])
    ax.legend(loc="upper center", bbox_to_anchor=(.5, -.11), ncol=4)
    save(fig, "comparison")

    trials = config["latency_trials"]
    if trials < 30:
        raise ValueError("Benchmark requires at least 30 validation trials")
    benchmark_indices = []
    for class_id in (0, 1):
        pool = np.flatnonzero(labels == class_id)
        count = trials // 2 if class_id == 0 else trials - trials // 2
        benchmark_indices.extend(pool[np.linspace(0, len(pool) - 1, count, dtype=int)].tolist())
    benchmark_rows = [rows[i] for i in benchmark_indices]
    timing, demos = {}, []
    for name in DISPLAY:
        artifact = f"{name}_baseline.pth" if name in anomaly else f"{name}_best.pth"
        predictor = open_predictor(root / "checkpoints" / artifact)
        is_anomaly = isinstance(predictor, AnomalyPredictor)
        options = {"render": False} if is_anomaly else {}
        for row in benchmark_rows[:3]:
            predictor.predict(root / row["image_path"], **options)
        times = [predictor.predict(root / row["image_path"], **options)["inference_seconds"] * 1000
                 for row in benchmark_rows]
        summary = {f"p{quantile}_ms": float(np.percentile(times, quantile)) for quantile in (50, 95, 99)}
        timing[name] = dict(summary, trials=trials, observations_ms=times)
        if not is_anomaly:
            continue

        flags = scores[name] >= results[name]["decision_threshold"]
        selected = []
        for caption, condition in (
            ("Correct normal", (labels == 0) & ~flags),
            ("Detected defect", (labels == 1) & flags),
            ("False positive", (labels == 0) & flags),
            ("Missed defect", (labels == 1) & ~flags),
        ):
            match = np.flatnonzero(condition)
            if len(match):
                selected.append((caption, rows[int(match[0])]))
        fig, axes = plt.subplots(len(selected), 3, squeeze=False, figsize=(8.8, 3.05 * len(selected)))
        for index, (caption, row) in enumerate(selected):
            result = predictor.predict(root / row["image_path"])
            for column, (title, field) in enumerate((("Original", "original_image"),
                                                     ("Exploratory heatmap", "heatmap"),
                                                     ("Overlay", "overlay"))):
                ax = axes[index, column]
                ax.imshow(result[field])
                ax.axis("off")
                ax.set_title(f"{caption} | {row['sample_id']}" if column == 0 else title, fontsize=9)
            demos.append(dict(validation_case=caption, sample_id=row["sample_id"],
                              image_path=row["image_path"], label=int(row["label"]), **scalar_result(result)))
        fig.suptitle(f"{DISPLAY[name]} exploratory anomaly localisation")
        fig.tight_layout()
        save(fig, f"{name}_heatmaps")

    fig, ax = plt.subplots(figsize=(7, 4.3))
    x = np.arange(len(DISPLAY))
    for i, quantile in enumerate((50, 95, 99)):
        ax.bar(x + (i - 1) * .23, [timing[name][f"p{quantile}_ms"] for name in DISPLAY],
               width=.21, color=COLORS[i], label=f"p{quantile}")
    ax.set(title=f"Single-image CPU latency on {trials} validation images",
           ylabel="Milliseconds", xticks=x, xticklabels=list(DISPLAY.values()))
    ax.legend()
    save(fig, "latency")
    atomic_json(directory / "comparison.json", {"validation_metrics": metrics, "latency": timing,
                "latency_samples": [row["sample_id"] for row in benchmark_rows], "demonstrations": demos})
    print(json.dumps({name: {key: val for key, val in item.items() if key != "observations_ms"}
                      for name, item in timing.items()}, indent=2))


if __name__ == "__main__":
    main()
