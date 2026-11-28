"""Capture read-only SQLite migration and model asset evidence."""
from contextlib import closing
from hashlib import file_digest
import json
from pathlib import Path
import sqlite3

from ai_engine.inference.defect_type import CHECKPOINT, Predictor
from ai_engine.inference.inspection import AVAILABLE_MODELS
from backend.config import PROJECT, Settings
from backend.main import app
from backend.services import Registry

EVIDENCE = PROJECT / "results/evidence"


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def write(name, value):
    (EVIDENCE / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def main():
    prior = json.loads((EVIDENCE / "phase9-integrity.json").read_text(encoding="utf-8"))
    registry = Registry()
    models = {}
    for key in AVAILABLE_MODELS:
        row = registry.describe(key)
        models[key] = {field: row[field] for field in ("available", "artifact_sha256", "threshold")}
        assert models[key] == prior["models"][key]
    type_hash = digest(CHECKPOINT)
    assert type_hash == prior["phase9_checkpoint_sha256"]
    multiclass = Predictor()
    saved_threshold = json.loads((EVIDENCE / "phase9-training.json").read_text())["abstention"]["threshold"]
    assert multiclass.threshold == saved_threshold
    charter = digest(PROJECT / "documentation/CAPSTONE_CHARTER.md")
    assert charter == prior["charter_sha256"]
    development = {name: digest(PROJECT / name) for name in prior["manifest_sha256"] if
                   Path(name).stem in {"train", "validation", "anomaly_train"}}
    assert all(value == prior["manifest_sha256"][name] for name, value in development.items())
    write("phase10-integrity.json", {"models": models, "multiclass": {"artifact_sha256": type_hash, "threshold": saved_threshold},
          "charter_sha256": charter, "development_manifest_sha256": development})
    write("phase10-openapi.json", app.openapi())

    runtime = Settings.from_env().runtime.resolve()
    database = runtime / "fabinspect.sqlite3"
    backup = max(runtime.glob("fabinspect.pre-phase10-*.sqlite3"), key=lambda p: p.stat().st_mtime)
    tables = ("users", "sessions", "inspections", "inspection_batches", "audit_logs", "system_events")
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
        connection.execute("ATTACH DATABASE ? AS pre_migration", (backup.as_uri() + "?mode=ro",))
        result = {"base_schema_version": connection.execute("PRAGMA user_version").fetchone()[0],
                  "inspection_extension_version": connection.execute("SELECT version FROM schema_extensions").fetchone()[0],
                  "integrity": connection.execute("PRAGMA integrity_check").fetchone()[0],
                  "backup_integrity": connection.execute("PRAGMA pre_migration.integrity_check").fetchone()[0],
                  "backup": str(backup.relative_to(PROJECT)), "records": {}}
        for table in tables:
            previous, current, missing = (connection.execute(query).fetchone()[0] for query in (
                f"SELECT COUNT(*) FROM pre_migration.{table}", f"SELECT COUNT(*) FROM main.{table}",
                f"SELECT COUNT(*) FROM (SELECT * FROM pre_migration.{table} EXCEPT SELECT * FROM main.{table})"))
            result["records"][table] = {"before": previous, "after": current, "changed_or_missing": missing}
    write("phase10-migration.json", result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
