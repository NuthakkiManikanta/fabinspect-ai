"""Allowlisted development research evidence for the local client."""
from functools import lru_cache
import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from backend.config import PROJECT
from backend.security import current_user

router = APIRouter(prefix="/research", dependencies=[Depends(current_user)])
Chart = Literal["roc", "precision_recall", "confusion", "ablation", "tiny", "border", "localisation"]
FIGURES = {"roc": "phase6_roc.png", "precision_recall": "phase6_precision_recall.png",
           "confusion": "phase5_confusion.png", "ablation": "phase6_ablation.png",
           "tiny": "phase6_tiny.png", "border": "phase6_border.png", "localisation": "phase6_localisation.png"}


def read(relative):
    return json.loads((PROJECT / "results" / relative).read_text(encoding="utf-8-sig"))


@router.get("")
@lru_cache(maxsize=1)
def research():
    data = read("metrics/phase2_summary.json")
    baseline = read("metrics/phase5/evaluation.json")
    enhanced = read("metrics/phase6/research.json")
    timing = read("evidence/phase7-http.json")["benchmark"]
    evaluated = read("metrics/phase6/benchmark.json")
    ablation = read("metrics/phase6/ablation.json")
    localisation = read("metrics/phase6/localisation.json")["border_probe"]
    models = {}
    for name, metrics in enhanced["evaluation"].items():
        source = baseline["models"].get(name, {})
        models[name] = {"metrics": metrics, "auroc_interval": enhanced["confidence"]["intervals"][name]["auroc"],
                        "model_p95_ms": evaluated[name]["p95_ms"], "http_p95_ms": timing[name]["http_p95_ms"],
                        "artifact_bytes": source.get("artifact_bytes", enhanced["artifact_bytes"]),
                        "duration_seconds": source.get("training_or_fit_seconds", enhanced["fit_seconds"]),
                        "duration_type": source.get("duration_type", "reference fitting"),
                        "tiny": enhanced["full_validation_diagnostic"][name]["tiny"]}
    textures = {}
    for texture, counts in baseline["textures"].items():
        textures[texture] = counts["normal"] + counts["defective"]
    return {
        "samples": data["samples"], "labels": data["labels"],
        "partitions": {key: data["partitions"][key] for key in ("train", "validation")},
        "textures": {key: sum(sum(phase["textures"][key].values())
                              for phase in data["partitions"].values()) for key in textures},
        "provenance": "LangFabric, Ni et al., Scientific Data. Local release identity remains unverified.",
        "provenance_url": "https://doi.org/10.1038/s41597-026-08651-9",
        "models": models, "selected_variant": enhanced["variant"],
        "ablations": {key: value["metrics"]["auroc"] for key, value in ablation["results"].items()},
        "border": {key: {field: value[field] for field in ("count", "fp_border", "tn_border")}
                   for key, value in localisation.items()},
        "kpis": read("metrics/phase6/kpi.json"), "development_count": sum(enhanced["development_counts"]["evaluation"].values()),
    }


@router.get("/figures/{figure}", response_class=FileResponse)
def figure_image(figure: Chart):
    path = PROJECT / "results" / "graphs" / FIGURES[figure]
    if not path.is_file():
        raise HTTPException(404, "Research figure unavailable.")
    return FileResponse(path, media_type="image/png")
