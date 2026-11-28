"""Record immutable Phase 8 inputs without opening raw image contents."""
from hashlib import file_digest
import json

from ai_engine.inference.inspection import AVAILABLE_MODELS
from backend.config import PROJECT
from backend.main import app
from backend.services import Registry


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def record(data, name):
    (PROJECT / "results/evidence" / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def main():
    previous = PROJECT / "results/evidence"
    baseline = previous / "phase3-checksums.json"
    expected_charter = json.loads(baseline.read_text(encoding="utf-8-sig"))["charter_sha256"]
    charter = digest(PROJECT / "documentation/CAPSTONE_CHARTER.md")
    manifests = {p.relative_to(PROJECT).as_posix(): digest(p) for p in (PROJECT / "dataset/manifests").glob("*.csv")}
    expected = json.loads((previous / "phase3-manifest-hashes.json").read_text(encoding="utf-8-sig"))
    design = json.loads((PROJECT / "results/metrics/phase6/development_design.json").read_text(encoding="utf-8"))
    expected["dataset/manifests/anomaly_train.csv"] = design["manifest_sha256"]["normal_reference"]
    comparisons = {key: manifests[key] == value.lower() for key, value in expected.items()}
    raw = [p for p in (PROJECT / "dataset/raw").rglob("*") if p.is_file()]
    cutoff = baseline.stat().st_mtime_ns
    newer = [p.relative_to(PROJECT).as_posix() for p in raw if p.stat().st_mtime_ns > cutoff]
    models = Registry()
    model_evidence = {key: {field: data[field] for field in ("available", "artifact_sha256", "threshold")}
                      for key in AVAILABLE_MODELS for data in (models.describe(key),)}
    data = {"charter_sha256": charter, "charter_matches": charter == expected_charter,
            "manifest_sha256": manifests, "baseline_manifest_matches": comparisons,
            "raw_inventory_count": len(raw), "raw_files_with_later_mtime": newer,
            "raw_content_rehashed": False, "models": model_evidence}
    record(data, "phase8-integrity.json")
    record(app.openapi(), "phase8-openapi.json")
    assert data["charter_matches"] and all(comparisons.values())
    assert len(raw) == 13358 and not newer and all(row["available"] for row in model_evidence.values())


if __name__ == "__main__":
    main()


