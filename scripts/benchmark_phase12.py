"""Matched, development-only performance benchmark for Phase 12."""
import csv
from hashlib import file_digest, sha256
import json
from importlib.metadata import distributions
from pathlib import Path
import platform
import sqlite3
from statistics import median
import sys
from time import perf_counter
from uuid import uuid4

from fastapi.testclient import TestClient
import numpy as np
import psutil
import torch

from ai_engine.inference.defect_type import CHECKPOINT, Predictor
from ai_engine.inference.inspection import decode_image
from backend.complete_inspection import complete
from backend.config import PROJECT, Settings
from backend.database import copy_database
from backend.main import create_app
from backend.security import add_user
from backend.services import Registry
from scripts.verify_production import run

EVIDENCE=PROJECT/"results/evidence"


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream,"sha256").hexdigest()


def write(name,data):
    (EVIDENCE/name).write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")


def inventory():
    sources=sorted(p for part in ("backend","ai_engine","frontend/src") for p in (PROJECT/part).rglob("*")
                   if p.is_file() and p.suffix in (".py",".tsx",".ts",".css"))
    fingerprint=sha256()
    for path in sources:
        fingerprint.update(path.relative_to(PROJECT).as_posix().encode()+bytes.fromhex(digest(path)))
    db=PROJECT/"runtime/fabinspect.sqlite3"
    backup=db.with_name("fabinspect.pre-phase12-"+uuid4().hex[:12]+".sqlite3")
    copy_database(db,backup)
    with sqlite3.connect(backup.as_uri()+"?mode=ro",uri=True) as connection:
        schema=connection.execute("SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY name").fetchall()
        integrity=connection.execute("PRAGMA integrity_check").fetchone()[0]
    write("phase12-environment.json",{"source_revision":"No Git HEAD; SHA-256 working source fingerprint",
          "source_sha256":fingerprint.hexdigest(),"files":len(sources),"platform":platform.platform(),
          "python":sys.version,"torch":torch.__version__,"cpu":platform.processor(),
          "memory_bytes":psutil.virtual_memory().total,"sqlite":sqlite3.sqlite_version,
          "dependencies":{d.metadata["Name"]:d.version for d in distributions() if d.metadata["Name"]},
          "backup":backup.name,"backup_integrity":integrity,"schema":schema,
          "checkpoint_reference":json.loads((EVIDENCE/"phase11-integrity.json").read_text())})


def distribution(values):
    return {"n":len(values),"median_ms":median(values)*1000,"p95_ms":float(np.percentile(values,95))*1000} if values else None


def main(phase):
    if phase not in ("before","after"):
        raise ValueError("Choose before or after")
    if phase=="before":
        inventory()
    with (PROJECT/"dataset/manifests/validation.csv").open(newline="",encoding="utf-8-sig") as stream:
        rows=list(csv.DictReader(stream))
    assert len(rows)==955 and all(r["partition"]=="validation" for r in rows)
    def load(row):
        name=Path(row["image_path"]).name
        return name,(PROJECT/row["image_path"]).read_bytes()
    samples=[*([r for r in rows if r["binary_label"]=="normal"][:15]),
             *([r for r in rows if r["binary_label"]=="defective"][:15])]
    fixtures=[load(row) for row in samples]
    runtime=PROJECT/"runtime"/("phase12-"+phase+"-"+uuid4().hex)
    registry=Registry()
    scratch={}
    with TestClient(create_app(Settings(runtime=runtime),registry=registry)) as client:
        secret=uuid4().hex
        with client.app.state.db.transaction() as session:
            add_user(session,"phase12-benchmark",secret,"OPERATOR")
        token=client.post("/api/v1/auth/login",json={"username":"phase12-benchmark","password":secret}).json()["access_token"]
        headers={"Authorization":"Bearer "+token}
        elapsed={}
        for model in ("resnet18","patchcore"):
            start=perf_counter()
            registry.load(model)
            elapsed[model]=perf_counter()-start
        start=perf_counter()
        classifier=Predictor()
        elapsed["defect_type"]=perf_counter()-start
        detector=registry.load("resnet18")[0]
        for name,data in fixtures:
            entry={"sample":name}
            start=perf_counter()
            rgb=decode_image(data)
            entry["decode"]=perf_counter()-start
            start=perf_counter()
            detector.transform(rgb)
            entry["preprocess"]=perf_counter()-start
            start=perf_counter()
            fields,_,_=complete(data,registry.load,lambda:classifier)
            entry["warm"]=perf_counter()-start
            entry.update({k:fields.get(k) for k in ("decision","score","defect_type","classification_status","detection_seconds","classification_seconds","localisation_seconds")})
            start=perf_counter()
            response=client.post("/api/v1/inspections",headers=headers,data={"mode":"complete"},files={"image":(name,data,"image/jpeg")})
            response.raise_for_status()
            entry["asgi"]=perf_counter()-start
            entry["persistence"]=response.json()["database_seconds"]
            scratch[name]=entry
        write(f"phase12-{phase}-inference.json",{"cold_seconds":elapsed,"samples":list(scratch.values()),
            "summary":{k:distribution([r[k] for r in scratch.values() if r[k] is not None]) for k in
                       ("decode","preprocess","warm","asgi","persistence","detection_seconds","classification_seconds","localisation_seconds")}})
        production={}
        for size,step,rate in ((30,31,60),(100,9,120)):
            session=run(client,token,[load(row) for row in rows[::step][:size]],rate)
            production[str(size)]=session
            write(f"phase12-{phase}-production.json",production)
            print(phase,size,session["actual_ipm"],session["median_seconds"],flush=True)


if __name__=="__main__":
    main(sys.argv[1])
