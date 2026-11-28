"""Recreate the deterministic pilot banks for matched single-image CPU timings."""
import json
from pathlib import Path
from time import perf_counter
import sys

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.data.preprocessing import Transform
from ai_engine.evaluation.benchmark import benchmark
from ai_engine.inference.anomaly import AnomalyPredictor
from ai_engine.models.anomaly import SpatialBackbone
from ai_engine.training.anomaly import development_data
from ai_engine.training.enhanced import construct_batches, fit_variants
from ai_engine.training.supervised import atomic_json


def main():
    project = Path.cwd()
    metrics = project / "results/metrics/phase6"
    design = json.loads((metrics / "development_design.json").read_text())
    config = design["configuration"]
    results = json.loads((metrics / "ablation.json").read_text())["results"]
    torch.set_num_threads(config["threads"])
    source = project / "checkpoints/patchcore_baseline.pth"
    frozen = torch.load(source, map_location="cpu", weights_only=True)
    backbone = SpatialBackbone(None)
    backbone.load_state_dict(frozen["backbone_weights"])
    reference, validation, _ = development_data(project, {"reference_limit": None}, False)
    by_sample = {row["sample_id"]: row for row in reference}
    pilot = [by_sample[sample] for sample in design["pilot_reference_ids"]]
    ids = set(design["roles"]["tuning"])
    tuning = [row for row in validation if row["sample_id"] in ids]
    transform = Transform.from_config(project / "configs/phase2.json")
    settings = {name: row["config"] for name, row in results.items() if name != "A0"}
    fitted, costs, fit_seconds = fit_variants(
        backbone, construct_batches(project, pilot, transform, config, "train"), settings, config)

    def load(name):
        if name == "A0":
            predictor = AnomalyPredictor(source, state=frozen)
        else:
            state = {"format_version": 1, "anomaly_model": "enhanced_patchcore",
                     "parameters": fitted[name], "preprocessing": vars(transform),
                     "scoring_config": settings[name], "backbone_weights": frozen["backbone_weights"],
                     "decision_threshold": results[name]["threshold"]}
            predictor = AnomalyPredictor(project / "checkpoints/enhanced_patchcore.pth", state=state)
        return predictor

    timings = benchmark(project, tuning, threads=config["threads"],
                        models={name: (name, "") for name in results}, predictor_factory=load)
    atomic_json(metrics / "pilot_benchmark.json", {"timing": timings, "fit_seconds": fit_seconds,
                "fit_component_seconds": costs, "note": "Pilot banks reconstructed from frozen settings. "
                "All banks co-reside in process memory; per-variant RSS is not isolated."})
    print("All ablation timing conditions recorded.", flush=True)


if __name__ == "__main__":
    main()
