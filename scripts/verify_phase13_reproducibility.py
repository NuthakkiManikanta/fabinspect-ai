"""Read-only manifest checks and an isolated copy/restore of the live SQLite database."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from backend.config import PROJECT
from backend.database import copy_database
from backend.main import app
from scripts.verify_phase12_integrity import digest

OUT=PROJECT/"results/evidence"


def save(name,value):
    (OUT/f"phase13-{name}.json").write_text(json.dumps(value,indent=2),encoding="utf-8")


def main():
    frozen=json.loads((OUT/"phase3-manifest-hashes.json").read_text(encoding="utf-8-sig"))
    hashes={name:digest(PROJECT/name) for name in frozen}
    assert all(hashes[key]==value.lower() for key,value in frozen.items())
    runtime=PROJECT/"runtime"
    live=runtime/"fabinspect.sqlite3"
    backup=runtime/("fabinspect.pre-phase13-"+uuid4().hex[:12]+".sqlite3")
    copy_database(live,backup)
    isolated=runtime/("phase13-restore-"+uuid4().hex)
    isolated.mkdir()
    restored=isolated/"fabinspect.sqlite3"
    copy_database(backup,restored)
    with closing(sqlite3.connect(restored.as_uri()+"?mode=ro",uri=True)) as conn:
        conn.execute("ATTACH DATABASE ? AS backup",(backup.as_uri()+"?mode=ro",))
        names=("users","sessions","inspections","inspection_batches","audit_logs","system_events",
               "production_sessions","production_inputs","production_items","production_events")
        tables={}
        for name in names:
            counts=[conn.execute(f"SELECT COUNT(*) FROM {source}.{name}").fetchone()[0] for source in ("main","backup")]
            delta=conn.execute(f"SELECT COUNT(*) FROM (SELECT * FROM backup.{name} EXCEPT SELECT * FROM main.{name})").fetchone()[0]
            assert counts[0]==counts[1] and delta==0
            tables[name]={"rows":counts[0],"missing_or_changed":delta}
        integrity=conn.execute("PRAGMA integrity_check").fetchone()[0]
        foreign=conn.execute("PRAGMA foreign_key_check").fetchall()
        schemas=conn.execute("SELECT version FROM schema_extensions ORDER BY version").fetchall()
        assert integrity=="ok" and not foreign
    runs=json.loads((OUT/"phase13-production.json").read_text())
    identifiers={item["id"] for run in runs.values() for item in run["items"]}
    dirs=sorted(runtime.glob("phase12-after-*"),key=lambda p:p.stat().st_mtime,reverse=True)
    stored=Counter()
    for candidate in dirs:
        available=identifiers & {p.name for p in (candidate/"artifacts").iterdir()}
        if not available:
            continue
        for identifier in available:
            for file in (candidate/"artifacts"/identifier).iterdir():
                if file.is_file():
                    stored[file.name]+=file.stat().st_size
        break
    save("reproducibility",{"manifest_sha256":hashes,"heldout_manifest_only":True,"backup":backup.name,
            "restored":str(restored.relative_to(PROJECT)),"sqlite_integrity":integrity,"foreign_key_errors":len(foreign),
            "schema_extensions":[row[0] for row in schemas],"tables":tables,"production_artifact_bytes":dict(stored),
            "production_artifact_inspection_count":len(available) if dirs else 0})
    save("openapi",app.openapi())


if __name__=="__main__":
    main()
