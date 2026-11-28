"""Verify the Phase 12 live backup round trip and unchanged checkpoint digests."""
from contextlib import closing
from hashlib import file_digest
import json
import sqlite3
from uuid import uuid4

from ai_engine.inference.defect_type import CHECKPOINT
from ai_engine.inference.inspection import AVAILABLE_MODELS
from backend.config import PROJECT
from backend.database import copy_database
from backend.main import app

EVIDENCE=PROJECT/"results/evidence"


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream,"sha256").hexdigest()


def save(name,data):
    (EVIDENCE/f"phase12-{name}.json").write_text(json.dumps(data,indent=2),encoding="utf-8")


def main():
    reference=json.loads((EVIDENCE/"phase11-integrity.json").read_text())
    checkpoints={}
    for name,row in reference["checkpoints"].items():
        path=CHECKPOINT if name=="multiclass" else PROJECT/"checkpoints"/AVAILABLE_MODELS[name][1]
        digest_value=digest(path)
        assert digest_value==row["artifact_sha256"]
        checkpoints[name]={"hash":digest_value,"saved_threshold_identical_bytes":row["threshold"]}
    files={"documentation/CAPSTONE_CHARTER.md":reference["charter"],**reference["manifests"]}
    actual={file:digest(PROJECT/file) for file in files}
    assert files==actual
    save("integrity",{"checkpoints":checkpoints,"unchanged_source_artifacts":actual})
    save("openapi",app.openapi())
    runtime=PROJECT/"runtime"
    before=json.loads((EVIDENCE/"phase12-environment.json").read_text())
    backup=runtime/before["backup"]
    root=runtime/("phase12-restore-"+uuid4().hex)
    root.mkdir()
    restored=root/"fabinspect.sqlite3"
    copy_database(backup,restored)
    with closing(sqlite3.connect(restored.as_uri()+"?mode=ro",uri=True)) as connection:
        connection.execute("ATTACH DATABASE ? AS old",(backup.as_uri()+"?mode=ro",))
        connection.execute("ATTACH DATABASE ? AS live",((runtime/"fabinspect.sqlite3").as_uri()+"?mode=ro",))
        integrity=connection.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_key_errors=connection.execute("PRAGMA foreign_key_check").fetchall()
        tables=("users","sessions","inspections","inspection_batches","audit_logs","system_events",
                "production_sessions","production_items","production_events","production_inputs")
        rows={}
        for table in tables:
            expected=connection.execute(f"SELECT count(*) FROM old.{table}").fetchone()[0]
            restored_count=connection.execute(f"SELECT count(*) FROM main.{table}").fetchone()[0]
            unchanged=connection.execute(f"SELECT count(*) FROM (SELECT * FROM old.{table} EXCEPT SELECT * FROM main.{table})").fetchone()[0]
            observed_live=connection.execute(f"SELECT count(*) FROM live.{table}").fetchone()[0]
            rows[table]={"backup":expected,"restored":restored_count,"live":observed_live,"changed_or_missing_in_restore":unchanged}
            assert expected==restored_count and unchanged==0
        assert integrity=="ok" and not foreign_key_errors
        save("database-reliability",{"backup":backup.name,"restored_to":str(restored.relative_to(PROJECT)),
              "integrity":integrity,"foreign_key_errors":len(foreign_key_errors),"tables":rows})


if __name__=="__main__":
    main()
