"""Render Phase 13 summaries exclusively from recorded results."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def evidence(name):
    return json.loads((ROOT / "results/evidence" / f"{name}.json").read_text(encoding="utf-8-sig"))


def save(fig, name):
    fig.tight_layout()
    fig.savefig(ROOT / "results/graphs" / f"phase13_{name}.png", dpi=150)
    plt.close(fig)


def main():
    evaluation = evidence("phase13-evaluation")
    parts = evidence("phase13-configuration")["parts"]
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    split, errors, texture, research = axes.ravel()
    names = ["Train", "Development validation", "Sealed manifest"]
    normals = [p["labels"]["normal"] for p in parts.values()]
    defects = [p["labels"]["defective"] for p in parts.values()]
    split.bar(names, normals, label="Normal")
    split.bar(names, defects, bottom=normals, label="Defective")
    split.set_title("Frozen manifest counts")
    split.legend()
    models = evaluation["binary"]
    names = list(models)
    x = np.arange(len(models))
    errors.bar(x - .17, [m["fp"] for m in models.values()], .34, label="False positives")
    errors.bar(x + .17, [m["fn"] for m in models.values()], .34, label="False negatives")
    errors.set(xticks=x, xticklabels=names, title="Development errors at saved thresholds")
    errors.tick_params(axis="x", labelrotation=20)
    errors.legend()
    textures = sorted(models["resnet18"]["per_texture"])
    for key in ("recall", "specificity"):
        values = [models["resnet18"]["per_texture"][t].get(key) for t in textures]
        texture.plot(textures, [v if v is not None else np.nan for v in values], "o-", label=key)
    texture.set(title="Binary ResNet18 by texture", ylim=(0, 1.05))
    texture.tick_params(axis="x", labelrotation=40)
    texture.legend()
    value = models["enhanced_patchcore"]["auroc"] - models["patchcore"]["auroc"]
    lo, hi = evaluation["enhanced_minus_patchcore"]["paired_auroc_delta"]
    research.axvline(0, ls="--", color="gray")
    research.hlines(0, lo, hi)
    research.plot(value, 0, "o")
    research.set(title="Enhanced minus standard PatchCore AUROC",
                 xlabel="Paired grouped 95% interval", yticks=[])
    save(fig, "dataset_errors_research")

    fig, panels = plt.subplots(2, 3, figsize=(11, 7))
    for ax, (name, metric) in zip(panels.flat, [*models.items(), ("complete", evaluation["complete"]["detection"])]):
        matrix = [[metric["tn"], metric["fp"]], [metric["fn"], metric["tp"]]]
        ax.imshow(matrix, cmap="Blues")
        for (y, x), count in np.ndenumerate(matrix):
            ax.text(x, y, str(count), ha="center", va="center", color="white" if count > max(map(max,matrix))/2 else "black")
        ax.set(title=name, xticks=[0,1], xticklabels=["PASS", "REJECT"],
               yticks=[0,1], yticklabels=["Normal", "Defective"])
    save(fig, "binary_confusion")

    history = evidence("phase12-comparison")
    current = evidence("phase13-inference")["summary"]
    production = evidence("phase13-production")
    fig, (latency, rates) = plt.subplots(1, 2, figsize=(12, 4))
    versions = ["Phase 12 before", "Phase 12 after", "Phase 13"]
    stages = ["warm", "asgi"]
    for i, (version, result) in enumerate(zip(versions, [*history["inference"].values(), current])):
        latency.bar(np.arange(len(stages))+(i-1)*.24, [result[s]["p95_ms"] for s in stages], .24, label=version)
    latency.set(title="Matched local p95 latency", ylabel="ms", xticks=range(2),
                xticklabels=["Pipeline", "In-process HTTP"])
    latency.legend()
    for i, (key, version) in enumerate(zip(("before","after","current"), versions)):
        values = [history["production"][n][key]["actual_ipm"] if key != "current" else production[n]["actual_ipm"] for n in ("30","100")]
        rates.bar(np.arange(2)+(i-1)*.24, values, .24, label=version)
    rates.set(title="Software production throughput", ylabel="images/min", xticks=range(2),
              xticklabels=["30 images","100 images"])
    rates.legend()
    save(fig, "performance")


if __name__ == "__main__":
    main()
