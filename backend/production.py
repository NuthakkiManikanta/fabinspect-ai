"""Bounded local scheduler and authenticated production simulation routes."""
import asyncio
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
import csv
from io import BytesIO, StringIO
from hashlib import sha256
import logging
from types import SimpleNamespace
from time import monotonic
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response
import numpy as np
from pydantic import BaseModel, Field
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from backend.config import PROJECT
from backend.database import utc
from backend.security import audit, current_user, roles
from backend.services import filename, inspect

router = APIRouter(prefix="/production")
writer = roles("ADMIN", "OPERATOR")
MAX_IMAGES = 120
MAX_BYTES = 120 * 1024 * 1024
logger = logging.getLogger(__name__)
TRANSITIONS = {
    "start": {"IDLE": "RUNNING"},
    "pause": {"RUNNING": "PAUSING"},
    "resume": {"PAUSED": "RUNNING"},
    "stop": {"IDLE": "STOPPING", "RUNNING": "STOPPING", "PAUSING": "STOPPING", "PAUSED": "STOPPING"},
}


class SessionSettings(BaseModel):
    rate: float = Field(ge=1, le=120)
    repeat: bool = False


def execute(session, sql, **params):
    return session.execute(text(sql), params)


@contextmanager
def change(db):
    with db.transaction() as session:
        execute(session, "BEGIN IMMEDIATE")
        yield session


def event(session, key, kind, detail=None):
    execute(session, "INSERT INTO production_events(session_id,timestamp,kind,detail) VALUES(:key,:now,:kind,:detail)",
            key=key, now=utc(), kind=kind, detail=detail)


def owned(session, key, user):
    row = execute(session, """SELECT p.*, u.username FROM production_sessions p JOIN users u ON p.owner=u.id
                            WHERE p.id=:key AND (p.owner=:owner OR :admin=1)""",
                  key=str(key), owner=user.id, admin=user.role == "ADMIN").mappings().first()
    if row is None:
        raise HTTPException(404, "Production session not found.")
    return row


def close_session(session, key, status, reason=None):
    execute(session, "UPDATE production_sessions SET status=:status,ended=:now,failure=:failure WHERE id=:key",
            status=status, now=utc(), failure=reason, key=key)
    execute(session, """UPDATE production_items SET status='SKIPPED'
                        WHERE session_id=:key AND status IN ('QUEUED','PROCESSING')""", key=key)
    execute(session, "UPDATE production_inputs SET payload=NULL WHERE session_id=:key", key=key)
    event(session, key, status, reason)


def recover_production(db):
    with change(db) as session:
        for key in execute(session, """SELECT id FROM production_sessions
                            WHERE status IN ('RUNNING','PAUSING','PAUSED','STOPPING')""").scalars().all():
            close_session(session, key, "INTERRUPTED", "Backend restarted. Completed inspections remain available.")


class Worker:
    """One scheduler shares the application inference semaphore with manual uploads."""
    def __init__(self, app):
        self.app = app
        self.done = asyncio.Event()
        self.wake = asyncio.Event()
        self.loop = asyncio.get_running_loop()
        self.next_at = 0.
        self.idle = True
        self.last_session = None

    def notify(self):
        self.loop.call_soon_threadsafe(self.wake.set)

    def claim(self):
        db = self.app.state.db
        with db.sessions() as session:
            runnable = execute(session, """SELECT id,status FROM production_sessions
                WHERE status IN ('RUNNING','PAUSING','STOPPING') LIMIT 1""").first()
        self.idle = runnable is None
        if self.idle:
            return None
        if runnable.status == "RUNNING" and runnable.id == self.last_session and monotonic() < self.next_at:
            return None
        with change(db) as session:
            active = execute(session, """SELECT * FROM production_sessions
                      WHERE status IN ('RUNNING','PAUSING','STOPPING') ORDER BY started LIMIT 1""").mappings().first()
            if not active:
                self.idle = True
                return None
            key, status = active["id"], active["status"]
            if status == "STOPPING":
                self.idle = True
                self.last_session = None
                close_session(session, key, "COMPLETED", "Stopped by operator.")
                return None
            if status == "PAUSING":
                self.idle = True
                execute(session, "UPDATE production_sessions SET status='PAUSED' WHERE id=:key", key=key)
                event(session, key, "PAUSED")
                return None
            if key == self.last_session and monotonic() < self.next_at:
                return None
            item = execute(session, """SELECT q.position,q.cycle,p.filename,p.payload
                FROM production_items q JOIN production_inputs p USING(session_id,position)
                WHERE q.session_id=:key AND q.status='QUEUED' ORDER BY q.cycle,q.position LIMIT 1""",
                           key=key).mappings().first()
            if not item:
                self.idle = True
                self.last_session = None
                close_session(session, key, "COMPLETED")
                return None
            execute(session, """UPDATE production_items SET status='PROCESSING'
                            WHERE session_id=:key AND position=:position AND cycle=:cycle""",
                    key=key, position=item["position"], cycle=item["cycle"])
            event(session, key, "PROCESSING", item["filename"])
            self.last_session, self.next_at = key, monotonic()+60/active["rate"]
            return key, active["owner"], item

    def process(self, claimed):
        key, owner, item = claimed
        request = SimpleNamespace(app=self.app, state=SimpleNamespace(request_id=str(uuid4())))
        user = SimpleNamespace(id=owner)
        upload = SimpleNamespace(filename=item["filename"], file=BytesIO(item["payload"] or b""))

        def save_link(session, result):
            change_count = execute(session, """UPDATE production_items SET status='COMPLETED',inspection_id=:inspection
                WHERE session_id=:key AND position=:position AND cycle=:cycle AND status='PROCESSING'""",
                inspection=result.id, key=key, position=item["position"], cycle=item["cycle"]).rowcount
            if change_count != 1:
                raise RuntimeError("Production item lost its claim")
            event(session, key, "INSPECTED", result.decision)

        try:
            inspect(request, user, upload, "resnet18", mode="complete", on_commit=save_link, retain_original=True)
        except Exception:
            logger.exception("Production persistence failed for session %s", key)
            with change(self.app.state.db) as session:
                close_session(session, key, "FAILED", "Could not persist an inspection; completed inspections were kept.")

    async def run(self):
        while not self.done.is_set():
            self.wake.clear()
            try:
                async with self.app.state.slots:
                    if self.done.is_set():
                        break
                    claimed = await run_in_threadpool(self.claim)
                    if claimed:
                        await run_in_threadpool(self.process, claimed)
                delay = max(0.001, self.next_at-monotonic()) if not self.idle and self.last_session else None
            except Exception:
                logger.exception("Production scheduler could not access its queue")
                delay = 1.0
            try:
                await asyncio.wait_for(self.wake.wait(), delay)
            except TimeoutError:
                pass


def add_inputs(db, key, user, inputs):
    with change(db) as session:
        row = owned(session, key, user)
        if row["status"] != "IDLE":
            raise HTTPException(409, "Add images before starting production.")
        count, existing_bytes = execute(session, """SELECT count(*),coalesce(sum(length(payload)),0)
                              FROM production_inputs WHERE session_id=:key""", key=str(key)).one()
        if not inputs or count+len(inputs)>MAX_IMAGES or existing_bytes+sum(len(data) for _, data in inputs)>MAX_BYTES:
            raise HTTPException(422, "Production queue exceeds 120 images or 120 MiB.")
        for index, (name, data) in enumerate(inputs, count+1):
            execute(session, "INSERT INTO production_inputs VALUES(:key,:position,:name,:data)",
                    key=str(key), position=index, name=filename(name), data=data)
        event(session, str(key), "QUEUED", str(len(inputs)))
        return {"queued": count+len(inputs)}


def validation_demo():
    """Fixed development manifest order, one per supported class and two normal samples."""
    from scripts.phase9_data import LABELS
    chosen, normal, output = set(), 0, []
    with (PROJECT / "dataset/manifests/validation.csv").open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            if row["partition"] != "validation":
                raise RuntimeError("Demonstration source is outside development validation.")
            kind = row["caption_defect_name"]
            if row["binary_label"] == "normal":
                if normal >= 2:
                    continue
                normal += 1
            elif LABELS.get(row["defect_code"], "").casefold() != kind.casefold() or kind in chosen:
                continue
            else:
                chosen.add(kind)
            path = (PROJECT / row["image_path"]).resolve()
            source_root = (PROJECT / "dataset/raw/LangFabric/LangFabric").resolve()
            if not path.is_relative_to(source_root) or path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                raise RuntimeError("Invalid development demonstration path.")
            category = kind.title().replace(" ", "_")
            demo = PROJECT / "DEMO_IMAGES" / ("NORMAL" if not kind else f"DEFECTIVE/{category}") / path.name
            if demo.is_file():
                data = demo.read_bytes()
                if sha256(data).hexdigest() == row["sha256"]:
                    output.append((demo.name, data))
                    continue
            data = path.read_bytes()
            if sha256(data).hexdigest() != row["sha256"]:
                raise RuntimeError("Development demonstration sample hash mismatch.")
            output.append((path.name, data))
    return output


@router.post("", status_code=201)
def create(request: Request, settings: SessionSettings, user=Depends(writer)):
    key = str(uuid4())
    with change(request.app.state.db) as session:
        existing = execute(session, """SELECT count(*) FROM production_sessions WHERE owner=:owner
            AND status IN ('IDLE','RUNNING','PAUSING','PAUSED','STOPPING')""", owner=user.id).scalar()
        drafts = execute(session, "SELECT count(*) FROM production_sessions WHERE status IN ('IDLE','PAUSED')").scalar()
        if existing or drafts >= 4:
            raise HTTPException(409, "Finish or stop an existing session before creating another.")
        execute(session, """INSERT INTO production_sessions(id,owner,status,rate,cycles,created)
            VALUES(:key,:owner,'IDLE',:rate,:cycles,:now)""", key=key, owner=user.id, rate=settings.rate,
                cycles=3 if settings.repeat else 1, now=utc())
        event(session, key, "IDLE")
        audit(session, request, user.id, "create_production", key)
    return {"id": key, "status": "IDLE"}


@router.post("/{key}/inputs")
def enqueue(request: Request, key: UUID, images: list[UploadFile] = File(...), user=Depends(writer)):
    db = request.app.state.db
    with db.sessions() as session:
        owned(session, key, user)
    limit = request.app.state.settings.upload_bytes
    if len(images)>min(8,request.app.state.settings.batch_limit):
        raise HTTPException(422, "Add images in groups of up to eight.")
    inputs = []
    for image in images:
        data = image.file.read(limit+1)
        if len(data)>limit:
            raise HTTPException(413, "An image exceeds the configured upload limit.")
        inputs.append((image.filename, data))
    return add_inputs(db, key, user, inputs)


@router.post("/{key}/demo")
def demo(request: Request, key: UUID, user=Depends(writer)):
    with request.app.state.db.sessions() as session:
        owned(session, key, user)
    return add_inputs(request.app.state.db, key, user, validation_demo())


@router.post("/{key}/control/{action}")
def control(request: Request, key: UUID, action: str, user=Depends(writer)):
    if action not in TRANSITIONS:
        raise HTTPException(404, "Unknown production action.")
    with change(request.app.state.db) as session:
        row = owned(session, key, user)
        key = row["id"]
        target = TRANSITIONS[action].get(row["status"])
        if target is None:
            raise HTTPException(409, "That action is unavailable in the current state.")
        if target == "RUNNING" and execute(session, """SELECT 1 FROM production_sessions WHERE id!=:key
                           AND status IN ('RUNNING','PAUSING','STOPPING') LIMIT 1""", key=key).scalar():
            raise HTTPException(409, "Another production session is active.")
        if action == "start":
            if not execute(session, "SELECT 1 FROM production_inputs WHERE session_id=:key LIMIT 1", key=key).scalar():
                raise HTTPException(409, "Queue at least one image before starting.")
            for cycle in range(1,row["cycles"]+1):
                execute(session, """INSERT INTO production_items(session_id,position,cycle,status)
                    SELECT session_id,position,:cycle,'QUEUED' FROM production_inputs WHERE session_id=:key""",
                    cycle=cycle,key=key)
            execute(session, "UPDATE production_sessions SET started=:now WHERE id=:key", key=key, now=utc())
        if action == "stop" and row["status"] in ("IDLE","PAUSED"):
            close_session(session, key, "COMPLETED", "Stopped by operator.")
            return {"status": "COMPLETED"}
        execute(session,"UPDATE production_sessions SET status=:status WHERE id=:key",status=target,key=key)
        event(session,key,target)
        audit(session, request, user.id, "production_" + action, key)
    request.app.state.production_worker.notify()
    return {"status":target}


def snapshot(session, row, *, details=False, live=False):
    import json
    key = row["id"]
    linked = execute(session, """SELECT i.payload FROM production_items p JOIN inspections i ON p.inspection_id=i.id
                          WHERE p.session_id=:key ORDER BY p.cycle,p.position""", key=key).scalars()
    results = [json.loads(item) if isinstance(item,str) else item for item in linked]
    slots = execute(session, "SELECT status,count(*) AS n FROM production_items WHERE session_id=:key GROUP BY status",
                    key=key).all()
    counts = Counter(r["decision"] for r in results)
    states = dict(slots)
    queued = execute(session, "SELECT count(*) FROM production_inputs WHERE session_id=:key", key=key).scalar()
    samples = [r["processing_seconds"] for r in results]
    start = datetime.fromisoformat(row["started"]) if row["started"] else None
    end = datetime.fromisoformat(row["ended"]) if row["ended"] else datetime.now(timezone.utc)
    elapsed = max(0., (end-start).total_seconds()) if start else 0.
    output = {field: row[field] for field in ("id","status","rate","cycles","created","started","ended","failure")}
    output.update(owner=row["username"], input_count=queued, planned=queued*row["cycles"], processed=len(results),
                  remaining=states.get("QUEUED",queued*row["cycles"] if row["status"]=="IDLE" else 0)+states.get("PROCESSING",0),
                  skipped=states.get("SKIPPED",0), counts={key:counts[key] for key in ("PASS","REJECT","HOLD")},
                  unknown=sum(r.get("classification_status")=="UNKNOWN" for r in results),
                  review=sum(bool(r.get("manual_review_required")) for r in results),
                  categories=dict(Counter(r["defect_type"] for r in results if r.get("defect_type"))),
                  rejection_rate=counts["REJECT"]/(counts["PASS"]+counts["REJECT"]) if counts["PASS"]+counts["REJECT"] else None,
                  elapsed_seconds=elapsed, actual_ipm=len(results)*60/elapsed if elapsed>0 else None,
                  mean_seconds=float(np.mean(samples)) if samples else None,
                  median_seconds=float(np.median(samples)) if samples else None,
                  p95_seconds=float(np.percentile(samples,95)) if len(samples)>=10 else None)
    if details:
        output["items"] = results[-20:] if live else results
        output["timeline"] = [{k: row[k] for k in ("timestamp", "decision", "processing_seconds")} for row in results]
        output["queue"] = [dict(entry) for entry in execute(session, """SELECT q.position,q.cycle,q.status,i.filename
              FROM production_items q JOIN production_inputs i USING(session_id,position) WHERE q.session_id=:key
              AND q.status IN ('QUEUED','PROCESSING') ORDER BY q.cycle,q.position LIMIT 5""",key=key).mappings()]
        if row["status"] == "IDLE":
            output["queue"] = [dict(entry) for entry in execute(session, """SELECT position,filename,'QUEUED' AS status,1 AS cycle
                                               FROM production_inputs WHERE session_id=:key ORDER BY position LIMIT 5""", key=key).mappings()]
        output["events"] = [dict(entry) for entry in execute(session, """SELECT id,timestamp,kind,detail
              FROM production_events WHERE session_id=:key ORDER BY id DESC LIMIT 25""",key=key).mappings()]
    return output


@router.get("")
def history(request: Request, status: str | None = Query(None,max_length=20), user=Depends(current_user)):
    with request.app.state.db.sessions() as session:
        rows = execute(session, """SELECT p.*,u.username FROM production_sessions p JOIN users u ON p.owner=u.id
            WHERE (p.owner=:owner OR :admin=1) AND (:status IS NULL OR p.status=:status)
            ORDER BY p.created DESC LIMIT 40""", owner=user.id, admin=user.role=="ADMIN", status=status).mappings().all()
        return [snapshot(session,row) for row in rows]


@router.get("/{key}")
def details(request: Request, key: UUID, live: bool = False, user=Depends(current_user)):
    with request.app.state.db.sessions() as session:
        return snapshot(session,owned(session,key,user),details=True,live=live)


@router.get("/{key}/preview/{position}", response_class=Response)
def preview(request: Request, key: UUID, position: int, user=Depends(current_user)):
    with request.app.state.db.sessions() as session:
        owned(session, key, user)
        data = execute(session,"SELECT payload FROM production_inputs WHERE session_id=:key AND position=:position",
                       key=str(key), position=position).scalar()
    if data and data.startswith(b"\xff\xd8\xff"):
        return Response(data,media_type="image/jpeg")
    if data and data.startswith(b"\x89PNG\r\n\x1a\n"):
        return Response(data,media_type="image/png")
    raise HTTPException(404,"Queued image preview unavailable.")


@router.get("/{key}/export")
def export(request: Request, key: UUID, kind: str = "results", user=Depends(current_user)):
    from backend.main import spreadsheet
    with request.app.state.db.transaction() as session:
        row = snapshot(session,owned(session,key,user),details=True)
        audit(session,request,user.id,"export_production",str(key))
    if kind == "results":
        return spreadsheet(row["items"])
    if kind != "summary":
        raise HTTPException(422,"Select results or summary.")
    output = StringIO(newline="")
    fields = {k:v for k,v in row.items() if k not in ("items","events","queue","timeline","owner","failure")}
    writer = csv.DictWriter(output,fieldnames=list(fields))
    writer.writeheader()
    writer.writerow(fields)
    return Response(output.getvalue(),media_type="text/csv",headers={"Content-Disposition":'attachment; filename="production-summary.csv"'})





