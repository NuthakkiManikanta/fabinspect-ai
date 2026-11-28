"""Verify Phase 11 migration and frozen artifact identities."""
from contextlib import closing
import json
import sqlite3

from ai_engine.inference.defect_type import CHECKPOINT, Predictor
from backend.config import PROJECT, Settings
from backend.main import app
from backend.services import Registry
from scripts.phase10_verify_assets import digest

ROOT=PROJECT/"results/evidence"


def save(name,value):
    (ROOT/name).write_text(json.dumps(value,indent=2)+"\n",encoding="utf-8")


def main():
    prior=json.loads((ROOT/"phase10-integrity.json").read_text())
    registry=Registry()
    originals={}
    for key, before in prior["models"].items():
        row=registry.describe(key)
        originals[key]={name:row[name] for name in before}
        assert originals[key]==before
    extra={"artifact_sha256":digest(CHECKPOINT),"threshold":Predictor().threshold}
    assert extra==prior["multiclass"]
    charter=digest(PROJECT/"documentation/CAPSTONE_CHARTER.md")
    assert charter==prior["charter_sha256"]
    manifests={name:digest(PROJECT/name) for name in prior["development_manifest_sha256"]}
    assert manifests==prior["development_manifest_sha256"]
    save("phase11-integrity.json",{"checkpoints":{**originals,"multiclass":extra},"charter":charter,"manifests":manifests})
    save("phase11-openapi.json",app.openapi())
    runtime=Settings.from_env().runtime.resolve()
    backup=max(runtime.glob("fabinspect.pre-phase11-*.sqlite3"),key=lambda path:path.stat().st_mtime)
    with closing(sqlite3.connect((runtime/"fabinspect.sqlite3").as_uri()+"?mode=ro",uri=True)) as connection:
        connection.execute("ATTACH DATABASE ? AS pre_migration",(backup.as_uri()+"?mode=ro",))
        details={"extensions":[row[0] for row in connection.execute("SELECT version FROM schema_extensions ORDER BY version")],
                 "integrity":connection.execute("PRAGMA integrity_check").fetchone()[0],
                 "backup_integrity":connection.execute("PRAGMA pre_migration.integrity_check").fetchone()[0],
                 "backup":backup.name,"existing_records":{}}
        for name in ("users","sessions","inspections","inspection_batches","audit_logs","system_events"):
            old, current, differences=(connection.execute(sql).fetchone()[0] for sql in (
                f"SELECT COUNT(*) FROM pre_migration.{name}",f"SELECT COUNT(*) FROM main.{name}",
                f"SELECT COUNT(*) FROM (SELECT * FROM pre_migration.{name} EXCEPT SELECT * FROM main.{name})"))
            details["existing_records"][name]={"before":old,"after":current,"changed_or_missing":differences}
        save("phase11-migration.json",details)


if __name__=="__main__":
    main()
