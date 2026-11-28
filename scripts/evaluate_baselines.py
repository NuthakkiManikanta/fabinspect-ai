"""Verify the four existing models, then freeze validation and benchmark evidence."""
import json
from pathlib import Path
import platform
import sys

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.evaluation.baselines import bootstrap, texture_metrics, validation_rows, verify_frozen
from ai_engine.evaluation.benchmark import benchmark
from ai_engine.training.supervised import atomic_json, sha256


def main():
    project = Path.cwd()
    torch.set_num_threads(6)
    validation = validation_rows(project)
    truth, scores, records = verify_frozen(project, validation)
    out = project / "results/metrics/phase5"
    existing = out / "evaluation.json"
    if existing.is_file():
        frozen = json.loads(existing.read_text(encoding="utf-8"))["models"]
        if any(row["artifact_sha256"] != frozen[name]["artifact_sha256"] or
               row["threshold"] != frozen[name]["threshold"] for name, row in records.items()):
            raise ValueError("A frozen baseline artifact or threshold changed")
    decisions = {name: values >= records[name]["threshold"] for name, values in scores.items()}
    timings = benchmark(project, validation)
    clusters = [row["related_group"] for row in validation]
    intervals = bootstrap(truth, scores, decisions, clusters)
    for name, row in records.items():
        row["latency"] = {key: value for key, value in timings[name].items() if key != "observations"}
        if sha256(project / row["artifact"]) != row["artifact_sha256"]:
            raise ValueError(f"Artifact changed during evaluation: {name}")
    out.mkdir(exist_ok=True)
    atomic_json(out / "benchmark_raw.json", timings)
    atomic_json(out / "evaluation.json", {
        "validation_count": len(validation), "defective_count": int(truth.sum()), "normal_count": int((1-truth).sum()),
        "environment": {"python": platform.python_version(), "platform": platform.platform(),
                        "torch": str(torch.__version__), "numpy": np.__version__,
                        "cpu": "Intel Core i5-12500H", "torch_threads": 6, "batch_size": 1},
        "models": records, "confidence": intervals,
        "textures": texture_metrics(validation, truth, scores, decisions),
        "held_out_contents_used": False, "formal_acceptance": False,
    })
    print("Verified saved Phase 4 figures and froze Phase 5 evidence.", flush=True)


if __name__ == "__main__":
    main()
