"""Phase 6 charts, matched timings, and exploratory localisation exports."""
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
from sklearn.metrics import precision_recall_curve, roc_curve
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.evaluation.baselines import validation_rows
from ai_engine.evaluation.benchmark import benchmark
from ai_engine.inference.anomaly import open_predictor, save_visuals, scalar_result
from ai_engine.inference.inspection import AVAILABLE_MODELS, ENHANCED
from ai_engine.training.enhanced import calibrate, calibration_report, probabilities
from ai_engine.training.supervised import atomic_json

COLORS = ("#49739c", "#007b72", "#b45333", "#76638d", "#222e3c")
BASE = "patchcore"


def main():
    root = Path.cwd()
    metrics = root / "results/metrics/phase6"
    out = root / "results/graphs"
    research = json.loads((metrics / "research.json").read_text())
    ablation = json.loads((metrics / "ablation.json").read_text())
    with (metrics / "final_development_scores.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    group_eval = [row for row in rows if row["role"] == "evaluation"]
    evaluation_metric = research["evaluation"]
    names = {key: value[0] for key, value in AVAILABLE_MODELS.items()}
    truth = np.array([int(row["label"]) for row in group_eval])
    evaluation_ids = {row["sample_id"] for row in group_eval}
    source_rows = validation_rows(root)
    validation = [row for row in source_rows if row["sample_id"] in evaluation_ids]
    timing = benchmark(root, validation, models=AVAILABLE_MODELS)
    atomic_json(metrics / "benchmark.json", timing)
    plt.style.use("seaborn-v0_8-whitegrid")

    def save(fig, name):
        fig.savefig(out / f"phase6_{name}.png", dpi=145, facecolor="white", bbox_inches="tight")
        plt.close(fig)

    def bar(title, ylabel, labels, values, output, colors=None):
        fig, ax = plt.subplots(figsize=(max(6.5, len(labels) * .85), 4.3))
        ax.bar(list(labels), values, color=colors or COLORS[0])
        ax.set(title=title, ylabel=ylabel)
        if len(labels) > 5:
            ax.tick_params(axis="x", rotation=35)
        fig.tight_layout()
        save(fig, output)

    bar("Five-model grouped development evaluation", "AUROC", list(names.values()),
        [evaluation_metric[key]["auroc"] for key in names], "auroc", COLORS)
    for kind in ("roc", "precision_recall"):
        fig, ax = plt.subplots(figsize=(6.8, 4.7))
        for (model, name), color in zip(names.items(), COLORS, strict=True):
            values = [float(row[model]) for row in group_eval]
            if kind == "roc":
                x, y, _ = roc_curve(truth, values)
                value = evaluation_metric[model]["auroc"]
            else:
                y, x, _ = precision_recall_curve(truth, values)
                value = evaluation_metric[model]["average_precision"]
            ax.plot(x, y, label=f"{name} ({value:.3f})", color=color)
        if kind == "roc":
            ax.plot([0, 1], [0, 1], "--", color="gray")
            ax.set(title="Development evaluation ROC", xlabel="False positive rate", ylabel="Recall")
        else:
            ax.axhline(truth.mean(), linestyle="--", color="gray")
            ax.set(title="Development evaluation precision and recall", xlabel="Recall", ylabel="Precision")
        ax.legend()
        save(fig, kind)

    records = ablation["results"]
    bar("Bounded pilot ablations on tuning only", "AUROC", list(records),
        [value["metrics"]["auroc"] for value in records.values()], "ablation",
        ["#007b72" if model == ablation["selected"] else "#49739c" for model in records])
    texture_cases = ("A4", "A2_LBP", "A2_GABOR", "A2_BOTH")
    bar("Matched compact deep reference and descriptor fusion", "Tuning AUROC", texture_cases,
        [records[key]["metrics"]["auroc"] for key in texture_cases], "descriptors", COLORS[:4])
    bar("Reference bank sizes for fitted architectures", "Number of bank embeddings",
        ["Frozen PatchCore", "Enhanced candidate"],
        [records["A0"]["bank_shape"][0], research["memory_bank_shape"][0]], "memory", COLORS[:2])

    fig, ax = plt.subplots(figsize=(7.2, 4.7))
    for (model, name), color in zip(names.items(), COLORS, strict=True):
        x, y = timing[model]["p95_ms"], evaluation_metric[model]["auroc"]
        ax.scatter(x, y, color=color, s=55)
        ax.annotate(name, (x, y), xytext=(5, 6), textcoords="offset points")
    ax.axvline(33.76, linestyle="--", color="#89949d", label="Frozen preliminary p95 cap")
    ax.set(title="Matched CPU latency and validation quality", xlabel="p95 CPU milliseconds", ylabel="AUROC")
    ax.legend()
    save(fig, "latency")

    diagnostic = research["full_validation_diagnostic"]
    tiny = diagnostic[BASE]["tiny"]["count"]
    bar(f"Detections among {tiny} caption-reported tiny validation defects", "Detected images",
        list(names.values()), [diagnostic[name]["tiny"]["detected"] for name in names], "tiny", COLORS)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    for index, (model, name) in enumerate(names.items()):
        lo, hi = research["confidence"]["intervals"][model]["auroc"]
        ax.plot([lo, hi], [index, index], color=COLORS[index], linewidth=3)
        ax.scatter(evaluation_metric[model]["auroc"], index, color=COLORS[index], zorder=3)
    ax.set(title="Grouped 95% AUROC intervals", xlabel="AUROC", yticks=list(range(len(names))),
           yticklabels=list(names.values()))
    save(fig, "confidence")

    calibration = research["calibration_evaluation"]
    all_truth = np.array([int(row["label"]) for row in rows])
    frozen_scores = np.array([float(row[BASE]) for row in rows])
    calibration_ids = [i for i, row in enumerate(rows) if row["role"] == "calibration"]
    test_indices = [i for i, row in enumerate(rows) if row["role"] == "evaluation"]
    group_by_sample = {row["sample_id"]: row["related_group"] for row in source_rows}
    parameters = calibrate(frozen_scores, all_truth, calibration_ids,
                           [group_by_sample[row["sample_id"]] for row in rows])
    frozen_calibration = None
    if parameters:
        frozen_calibration = calibration_report(probabilities(frozen_scores[test_indices], parameters),
                                                all_truth[test_indices],
                                                float(all_truth[calibration_ids].mean()))
        atomic_json(metrics / "reference_calibration.json",
                    {"parameters": parameters, "evaluation": frozen_calibration, "artifact_modified": False})
    if calibration:
        fig, ax = plt.subplots(figsize=(6.2, 4.7))
        bins = calibration["bins"]
        ax.plot([0, 1], [0, 1], "--", color="gray", label="Ideal")
        ax.scatter([row["mean_probability"] for row in bins],
                   [row["positive_fraction"] for row in bins],
                   s=[20 + 1.5 * row["count"] for row in bins], color=COLORS[1], label="Enhanced evaluation bins")
        if frozen_calibration:
            ref_bins = frozen_calibration["bins"]
            ax.scatter([row["mean_probability"] for row in ref_bins],
                       [row["positive_fraction"] for row in ref_bins], marker="s",
                       color=COLORS[2], label="Frozen reference with separate calibrator")
        ax.set(title=f"Development reliability | Brier {calibration['brier']:.3f}",
               xlabel="Mean calibrated score", ylabel="Observed defect fraction", xlim=(0, 1), ylim=(0, 1))
        ax.legend()
        save(fig, "calibration")

    thresholds = research["thresholds"]
    reference, candidate = [open_predictor(root / "checkpoints" / AVAILABLE_MODELS[name][1])
                            for name in (BASE, ENHANCED)]
    flags = lambda row, model: float(row[model]) >= thresholds[model]
    predicates = (
        ("Both normal", lambda row: row["label"] == "0" and not any(flags(row, m) for m in (BASE, ENHANCED))),
        ("Tiny defect", lambda row: row["caption_extent"] == "tiny"),
        ("Caption edge or side defect", lambda row: row["label"] == "1" and row["edge_caption"] == "True"),
        ("Enhanced false positive", lambda row: row["label"] == "0" and flags(row, ENHANCED)),
        ("Enhanced missed defect", lambda row: row["label"] == "1" and not flags(row, ENHANCED)),
    )
    selected = [(label, next((row for row in group_eval if condition(row)), None))
                for label, condition in predicates]
    selected = [(label, row) for label, row in selected if row is not None]
    examples = []
    for figure, cases in (("localisation", selected), ("failures", selected[-2:])):
        fig, axes = plt.subplots(len(cases), 3, figsize=(8.4, len(cases) * 2.9), squeeze=False)
        for index, (category, row) in enumerate(cases):
            source = root / row["image_path"]
            predictions = [model.predict(source) for model in (reference, candidate)]
            axes[index, 0].imshow(predictions[0]["original_image"])
            axes[index, 0].set_title(f"{category}\n{row['sample_id']}", fontsize=9)
            for column, value in enumerate(predictions, 1):
                axes[index, column].imshow(value["overlay"])
                label = "Frozen PatchCore" if column == 1 else "Enhanced PatchCore"
                axes[index, column].set_title(f"{label}\n{value['predicted_class']}", fontsize=9)
                if figure == "localisation":
                    directory = out / "phase6_examples" / row["sample_id"] / value["model"]
                    save_visuals(value, directory)
                    examples.append(dict(sample_id=row["sample_id"], case=category, **scalar_result(value)))
            for ax in axes[index]:
                ax.axis("off")
        fig.suptitle("Exploratory localisation on identical fabric images")
        fig.tight_layout()
        save(fig, figure)

    border = {}
    for name, model in ((BASE, reference), (ENHANCED, candidate)):
        false = [row for row in group_eval if row["label"] == "0" and flags(row, name)][:16]
        correct = [row for row in group_eval if row["label"] == "0" and not flags(row, name)]
        matches = []
        for entry in false:
            match = next((row for row in correct if row["texture"] == entry["texture"]), None)
            if match is None:
                continue
            observations = []
            for row in (entry, match):
                grid = model.predict(root / row["image_path"])["spatial_grid"]
                y, x = np.unravel_index(np.argmax(grid), grid.shape)
                margin = max(1, round(min(grid.shape) * .1))
                peak = min(y, x, grid.shape[0] - y - 1, grid.shape[1] - x - 1) < margin
                observations.append({"sample_id": row["sample_id"], "peak_outer_band": bool(peak)})
            matches.append({"fp": observations[0], "tn": observations[1]})
            correct.remove(match)
        border[name] = {"pairs": matches, "count": len(matches),
                        "fp_border": sum(pair["fp"]["peak_outer_band"] for pair in matches),
                        "tn_border": sum(pair["tn"]["peak_outer_band"] for pair in matches)}
    fig, ax = plt.subplots(figsize=(6.4, 4.5))
    x = np.arange(2)
    for index, name in enumerate((BASE, ENHANCED)):
        row = border[name]
        values = [row[key] / max(row["count"], 1) for key in ("fp_border", "tn_border")]
        ax.bar(x + (index - .5)*.31, values, width=.3, label=f"{names[name]} (n={row['count']})",
               color=COLORS[index])
    ax.set(title="Outer-band maxima in texture-matched normal cases", ylabel="Observed proportion",
           xticks=x, xticklabels=["False positives", "True negatives"], ylim=(0, 1.05))
    ax.legend()
    save(fig, "border")
    atomic_json(metrics / "localisation.json", {"examples": examples, "border_probe": border,
                "edge_subgroup": "Caption position proxy, no pixel-level validation"})

    threshold_p95 = 33.76
    candidate_eval, base_eval = evaluation_metric[ENHANCED], evaluation_metric[BASE]
    delta = candidate_eval["auroc"] - base_eval["auroc"]
    p95 = timing[ENHANCED]["p95_ms"]
    meets_auc = candidate_eval["auroc"] >= .891 and delta >= .02
    meets_latency = (p95 <= threshold_p95 and candidate_eval["recall"] >= base_eval["recall"]
                     and candidate_eval["auroc"] >= base_eval["auroc"]
                     and candidate_eval["tiny"]["detected"] >= base_eval["tiny"]["detected"])
    kpis = [
        {"KPI": "KPI-1", "Status": "Exploratory target achieved" if meets_auc else "Exploratory target not achieved",
         "Evidence": f"AUROC {candidate_eval['auroc']:.3f}, paired score difference {delta:+.3f}. Formal acceptance pending."},
        {"KPI": "KPI-2", "Status": "Blocked", "Evidence": "Approved RGB mask interpretation and pixel protocol pending."},
        {"KPI": "KPI-3", "Status": "Exploratory target achieved" if meets_latency else "Exploratory target not achieved",
         "Evidence": (f"p95 {p95:.2f} ms, fixed cap 33.76 ms. Quality check uses paired AUROC, recall "
                      "and tiny-subgroup detections without regression.")},
        {"KPI": "KPI-4", "Status": "Blocked", "Evidence": "Approved critical defects and operating conditions pending."},
        {"KPI": "KPI-5", "Status": "Blocked", "Evidence": "Independent condition lineage and agreed condition-gap contract pending."},
        {"KPI": "KPI-6", "Status": ("Exploratory target achieved" if calibration and frozen_calibration
                                    and calibration["ece"] <= min(.05, frozen_calibration["ece"])
                                    else "Exploratory target not achieved" if calibration and frozen_calibration
                                    else "Blocked"),
         "Evidence": (f"ECE {calibration['ece']:.3f} vs separately calibrated frozen reference "
                      f"{frozen_calibration['ece']:.3f}; formal acceptance pending."
                      if calibration and frozen_calibration else "Insufficient comparative calibration support.")},
    ]
    atomic_json(metrics / "kpi.json", kpis)
    print(f"Rendered Phase 6 evidence and measured 30 trials for each of {len(timing)} models.", flush=True)


if __name__ == "__main__":
    main()
