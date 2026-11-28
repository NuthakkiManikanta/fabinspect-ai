"""Render validation-only evidence from the completed supervised runs."""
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
from PIL import Image
from sklearn.metrics import ConfusionMatrixDisplay, precision_recall_curve, roc_curve
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.evaluation.binary import validation_metrics
from ai_engine.inference.supervised import FabricPredictor


def main():
    project = Path.cwd()
    metrics_dir = project / "results/metrics/phase3"
    out = project / "results/graphs"
    out.mkdir(parents=True, exist_ok=True)
    plt.style.use("seaborn-v0_8-whitegrid")
    torch.set_num_threads(6)
    models = {"cnn": "Custom CNN", "resnet18": "ResNet18"}
    reports, predictions, demos = {}, {}, []
    colors = ("#205f93", "#b4542e")

    def save(fig, name):
        fig.savefig(out / f"phase3_{name}.png", dpi=150, bbox_inches="tight", facecolor="white")
        plt.close(fig)

    for name, label in models.items():
        report = reports[name] = json.loads((metrics_dir / f"{name}.json").read_text())
        with (metrics_dir / f"{name}_predictions.csv").open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        predictions[name] = rows
        history = report["history"]
        epochs = [row["epoch"] for row in history]
        for measure in ("accuracy", "loss"):
            train = [row[f"train_{measure}"] for row in history]
            validation = [row["validation"][measure] if measure == "accuracy"
                          else row["validation_loss"] for row in history]
            fig, ax = plt.subplots(figsize=(6.4, 4.0))
            ax.plot(epochs, train, "o-", color=colors[0], label="Training")
            ax.plot(epochs, validation, "s-", color=colors[1], label="Validation")
            ax.set(title=f"{label} {measure} by epoch", xlabel="Epoch", ylabel=measure.title(), xticks=epochs)
            ax.legend()
            save(fig, f"{name}_{measure}")
        fig, ax = plt.subplots(figsize=(5.2, 4.5))
        ConfusionMatrixDisplay(np.asarray(report["validation"]["confusion_matrix"]),
                               display_labels=["Normal", "Defective"]).plot(
                                   ax=ax, cmap="Blues", colorbar=False, values_format="d")
        ax.set_title(f"{label} validation confusion matrix")
        save(fig, f"{name}_confusion")

        predictor = FabricPredictor(project / "checkpoints" / f"{name}_best.pth")
        choices = []
        for expected, correct in ((0, True), (1, True), (0, False), (1, False)):
            match = next((row for row in rows if int(row["label"]) == expected
                          and ((float(row["defective_probability"]) >= report["threshold"]) == expected) == correct), None)
            if match:
                choices.append(match)
        for row in choices:
            result = predictor.predict(project / row["image_path"])
            demos.append(dict(sample_id=row["sample_id"], image_path=row["image_path"],
                              actual_class="defective" if int(row["label"]) else "normal", **result))

    label_array = np.array([int(row["label"]) for row in predictions["cnn"]])
    if any([row["sample_id"] for row in rows] != [row["sample_id"] for row in predictions["cnn"]]
           for rows in predictions.values()):
        raise ValueError("Validation comparison must use identical samples")
    reference = validation_metrics(label_array, np.zeros_like(label_array, dtype=float))
    prevalence = label_array.mean()
    for plot in ("roc", "precision_recall"):
        fig, ax = plt.subplots(figsize=(6.4, 4.5))
        for (name, title), color in zip(models.items(), colors, strict=True):
            scores = [float(row["defective_probability"]) for row in predictions[name]]
            if plot == "roc":
                x, y, _ = roc_curve(label_array, scores)
                measure = f'AUROC {reports[name]["validation"]["auroc"]:.3f}'
            else:
                y, x, _ = precision_recall_curve(label_array, scores)
                measure = f'AP {reports[name]["validation"]["average_precision"]:.3f}'
            ax.plot(x, y, color=color, label=f"{title} ({measure})")
        if plot == "roc":
            ax.plot([0, 1], [0, 1], "--", color="#666666", label="Always-normal ranking")
            ax.set(title="Validation ROC curves", xlabel="False positive rate", ylabel="True positive rate")
        else:
            ax.axhline(prevalence, linestyle="--", color="#666666", label=f"Prevalence ({prevalence:.3f})")
            ax.set(title="Validation precision-recall curves", xlabel="Recall", ylabel="Precision")
        ax.legend(loc="best")
        save(fig, plot)

    measures = ("accuracy", "balanced_accuracy", "precision", "recall", "f1", "auroc", "average_precision")
    fig, ax = plt.subplots(figsize=(10, 4.5))
    positions = np.arange(len(measures))
    for index, (label, values, color) in enumerate([
        ("Always normal", reference, "#77848e"),
        *[(label, reports[name]["validation"], color)
          for (name, label), color in zip(models.items(), colors, strict=True)],
    ]):
        ax.bar(positions + (index - 1) * .24, [values[key] for key in measures],
               width=.23, color=color, label=label)
    ax.set(title="Exploratory validation performance", ylabel="Metric value", ylim=(0, 1.05),
           xticks=positions, xticklabels=["Accuracy", "Balanced acc.", "Precision", "Recall", "F1", "AUROC", "Avg. precision"])
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.11), ncol=3)
    save(fig, "comparison")

    fig, ax = plt.subplots(figsize=(5.8, 4))
    times = [reports[name]["training_seconds"] / 60 for name in models]
    bars = ax.bar(list(models.values()), times, color=colors)
    ax.bar_label(bars, fmt="%.2f min", padding=3)
    ax.set(title="CPU training time including feature extraction", ylabel="Minutes", ylim=(0, max(times) * 1.2))
    save(fig, "duration")

    fig, axes = plt.subplots(2, 4, figsize=(12.5, 6.3))
    for axis in axes.flat:
        axis.axis("off")
    for index, name in enumerate(models):
        for axis, demo in zip(axes[index], (row for row in demos if row["model"] == name)):
            with Image.open(project / demo["image_path"]) as image:
                axis.imshow(image.resize((224, 224)))
            axis.set_title(f"{models[name]} | {demo['sample_id']}\n"
                           f"{demo['actual_class']} as {demo['predicted_class']}\n"
                           f"P(defect) {demo['defective_probability']:.3f}", fontsize=9)
    fig.suptitle("Representative validation predictions")
    fig.tight_layout()
    save(fig, "predictions")
    output = {"always_normal": reference, "demonstrations": demos}
    (metrics_dir / "comparison.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
