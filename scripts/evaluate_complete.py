"""Evaluate the complete pipeline on the frozen development validation only."""
import csv
from collections import Counter
import json
from pathlib import Path
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
import torch

from ai_engine.inference.defect_type import CLASSES, Predictor
from backend.complete_inspection import complete
from backend.services import Registry
from scripts.phase9_data import LABELS

ROOT = Path(__file__).resolve().parents[1]


def main():
    torch.set_num_threads(4)
    registry = Registry(ROOT)
    classifier = Predictor()
    for model in ("resnet18", "patchcore"):
        registry.load(model)
    results = []
    with (ROOT / "dataset/manifests/validation.csv").open(newline="", encoding="utf-8-sig") as stream:
        for i, raw in enumerate(csv.DictReader(stream), 1):
            assert raw["partition"] == "validation"
            content = (ROOT / raw["image_path"]).read_bytes()
            start = perf_counter()
            fields, _, visuals = complete(content, registry.load, lambda: classifier)
            elapsed = perf_counter() - start
            candidate = LABELS.get(raw["defect_code"])
            target = candidate if candidate and candidate.casefold() == raw["caption_defect_name"].casefold() else None
            results.append({"sample_id": raw["sample_id"], "binary_label": raw["binary_label"],
                            "observed_caption": raw["caption_defect_name"], "supported_type": target,
                            "seconds": elapsed, **fields, "map_assets": sorted(visuals)})
            if i % 100 == 0:
                print(f"{i} validation images processed", flush=True)
    actual = [r["binary_label"] == "defective" for r in results]
    rejected = [r["decision"] == "REJECT" for r in results]
    detection = Counter((r["binary_label"], r["decision"]) for r in results)
    precision, recall, f1, _ = precision_recall_fscore_support(actual, rejected, average="binary", zero_division=0)
    supported = [r for r in results if r["supported_type"]]
    admitted = [r for r in supported if r["decision"] == "REJECT"]
    per_class = {}
    for label in CLASSES:
        subset = [r for r in supported if r["supported_type"] == label]
        hits = [r for r in subset if r["decision"] == "REJECT"]
        per_class[label] = {"support": len(subset), "rejected": len(hits),
                            "correct_type": sum(r["defect_type"] == label for r in hits),
                            "wrong_type": sum(bool(r["defect_type"]) and r["defect_type"] != label for r in hits),
                            "unknown": sum(r["classification_status"] == "UNKNOWN" for r in hits)}
    summary = {
        "validation_count": len(results),
        "decision_counts": {f"{label}_{decision}": detection[label, decision]
                            for label in ("normal", "defective") for decision in ("PASS", "REJECT", "HOLD")},
        "detection_accuracy": (detection["normal", "PASS"] + detection["defective", "REJECT"])/len(results),
        "precision": precision, "recall": recall, "f1": f1,
        "supported_per_class": per_class, "supported_count": len(supported), "supported_rejected": len(admitted),
        "correct_type": sum(r["defect_type"] == r["supported_type"] for r in admitted),
        "wrong_type": sum(bool(r["defect_type"]) and r["defect_type"] != r["supported_type"] for r in admitted),
        "unknown_type": sum(r["classification_status"] == "UNKNOWN" for r in admitted),
        "unavailable_type": sum(r["classification_status"] == "UNAVAILABLE" for r in admitted),
        "unsupported": dict(Counter((r["observed_caption"] + ": " + r["decision"] + "/" + r["classification_status"])
                                   for r in results if r["binary_label"] == "defective" and not r["supported_type"])),
        "localised_rejects": sum(r["localisation_status"] == "AVAILABLE" for r in results),
        "manual_reviews": sum(r["manual_review_required"] for r in results),
        "warm_latency_ms": {bucket: {"count": len(rows), "median": float(np.median([r["seconds"] for r in rows])*1000),
                                     "p95": float(np.percentile([r["seconds"] for r in rows],95)*1000)}
                            for bucket, rows in (("all", results), ("reject", [r for r in results if r["decision"]=="REJECT"])) if rows},
        "timing_scope": "Warm orchestration including decoding and map rendering, excluding HTTP transfer and persistence",
    }
    evidence = ROOT / "results/evidence"
    (evidence / "phase10-evaluation.json").write_text(json.dumps({"summary": summary, "predictions": results}, indent=2), encoding="utf-8")
    axes_labels = [*CLASSES, "Unknown", "Not rejected", "Unavailable"]
    matrix = confusion_matrix([r["supported_type"] for r in supported],
                              [("Not rejected" if r["decision"] != "REJECT" else r["defect_type"]
                                or ("Unknown" if r["classification_status"] == "UNKNOWN" else "Unavailable")) for r in supported],
                              labels=axes_labels)[:8]
    binary = [[detection[label, decision] for decision in ("PASS", "REJECT", "HOLD")] for label in ("normal", "defective")]
    fig, (left, right) = plt.subplots(1, 2, figsize=(15, 6), gridspec_kw={"width_ratios":[1,3]})
    for ax, values, xs, ys, title in ((left, binary, ["PASS", "REJECT", "HOLD"], ["Normal", "Defective"], "Binary decisions"),
                                       (right, matrix, axes_labels, CLASSES, "End-to-end supported defect types")):
        values = np.asarray(values)
        ax.imshow(values, cmap="Blues")
        ax.set(xticks=range(len(xs)), xticklabels=xs, yticks=range(len(ys)), yticklabels=ys, title=title)
        ax.tick_params(axis="x", labelrotation=45)
        for (y,x), value in np.ndenumerate(values):
            ax.text(x, y, str(value), ha="center", va="center", color="white" if value > values.max()/2 else "black")
    fig.tight_layout()
    fig.savefig(ROOT / "results/graphs/phase10_confusion.png", dpi=160)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
