"""Versioned local inspection API."""
import asyncio
from collections import Counter
from contextlib import asynccontextmanager
import csv
from datetime import date, datetime, timedelta, timezone
from io import StringIO
import logging
from time import monotonic, perf_counter
from typing import Literal
from uuid import UUID, uuid4

import numpy as np
import psutil
import torch
from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from sqlalchemy import delete, func, or_, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from ai_engine.inference.inspection import AVAILABLE_MODELS
from backend.config import PROJECT, Settings
from backend.production import Worker, recover_production, router as production_router
from backend.database import Batch, Database, Event, Inspection, Token, User, utc
from backend.schemas import BatchResult, ErrorResult, InspectionResult, ModelResult, SessionResult, UserCreate, UserResult
from backend.security import Credentials, LoginLimiter, add_user, audit, current_user, login, roles
from backend.services import ARTIFACTS, Registry, cleanup_artifacts, inspect, recover
from backend.research import router as research_router
from backend.defect_types import router as defect_type_router

ModelId = Literal["cnn", "resnet18", "patchcore", "padim", "enhanced_patchcore"]
Decision = Literal["PASS", "REJECT", "HOLD"]
InspectionMode = Literal["individual", "complete"]
Localiser = Literal["patchcore", "enhanced_patchcore"]
writer = roles("ADMIN", "OPERATOR")
admin = roles("ADMIN")
api = APIRouter(prefix="/api/v1", responses={
    code: {"model": ErrorResult} for code in (400, 401, 403, 404, 408, 413, 422, 429, 503)
})
logger = logging.getLogger("uvicorn.error")


def failure(request_id, status, code, message, headers=None):
    return JSONResponse(status_code=status, headers=headers,
                        content={"request_id": request_id, "error": {"code": code, "message": message}})


class RequestControls:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request_id = str(uuid4())
        scope.setdefault("state", {})["request_id"] = request_id
        state = scope["app"].state
        upload = (scope["method"] == "POST" and
                  (scope["path"] in ("/api/v1/inspections", "/api/v1/inspections/batch", "/api/v1/defect-types")
                   or (scope["path"].startswith("/api/v1/production/") and scope["path"].endswith("/inputs"))))
        starting = perf_counter()
        status = 500

        async def outgoing(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [*message.get("headers", []), (b"x-request-id", request_id.encode()),
                                      (b"x-content-type-options", b"nosniff"), (b"cache-control", b"no-store"),
                                      (b"x-frame-options", b"DENY"), (b"referrer-policy", b"no-referrer"),
                                      (b"permissions-policy", b"camera=(), microphone=(), geolocation=()")]
                if scope["path"].startswith("/api/"):
                    message["headers"].append((b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'"))
            await send(message)

        def error(status, code, message):
            return failure(request_id, status, code, message)(scope, receive, outgoing)

        acquired = False
        try:
            if scope["method"] == "POST":
                headers = dict(scope["headers"])
                length = headers.get(b"content-length")
                limit = state.settings.request_bytes if upload else 16 * 1024
                if length is not None and (not length.isdigit() or len(length) > 16):
                    return await error(400, "invalid_length", "Invalid request length.")
                if length and int(length) > limit:
                    return await error(413, "request_too_large", "Upload request exceeds the limit.")
                if upload:
                    try:
                        await asyncio.wait_for(state.slots.acquire(), state.settings.queue_timeout)
                        acquired = True
                    except TimeoutError:
                        return await error(503, "busy", "Inspection capacity is busy. Retry later.")
                messages, total = [], 0
                try:
                    async with asyncio.timeout(state.settings.request_read_timeout):
                        while True:
                            message = await receive()
                            if message["type"] == "http.disconnect":
                                return
                            total += len(message.get("body", b""))
                            if total > limit:
                                return await error(413, "request_too_large", "Upload request exceeds the limit.")
                            messages.append(message)
                            if not message.get("more_body"):
                                break
                except TimeoutError:
                    return await error(408, "upload_timeout", "Upload timed out.")
                pending = iter(messages)

                async def replay():
                    next_message = next(pending, None)
                    return next_message if next_message is not None else await receive()

                return await self.app(scope, replay, outgoing)
            await self.app(scope, receive, outgoing)
        finally:
            if acquired:
                state.slots.release()
            logger.info("request_id=%s method=%s status=%d elapsed_ms=%.1f",
                        request_id, scope["method"], status, (perf_counter() - starting) * 1000)


def create_app(settings=None, registry=None):
    settings = settings or Settings.from_env()
    runtime = settings.runtime.resolve()
    if runtime == PROJECT or runtime.is_relative_to(PROJECT / "dataset") or runtime.is_relative_to(PROJECT / "checkpoints"):
        raise ValueError("Runtime must be a separate directory outside protected assets")

    @asynccontextmanager
    async def lifespan(app):
        runtime.mkdir(parents=True, exist_ok=True)
        app.state.artifacts = runtime / "artifacts"
        app.state.artifacts.mkdir(exist_ok=True)
        app.state.settings = settings
        app.state.db = Database(runtime / "fabinspect.sqlite3")
        app.state.db.initialize()
        recover(app.state.db)
        recover_production(app.state.db)
        cleanup_artifacts(app.state.db, app.state.artifacts, settings.retention_days)
        app.state.registry = registry or Registry()
        app.state.limiter = LoginLimiter(settings)
        app.state.slots = asyncio.Semaphore(settings.concurrency)
        app.state.started = monotonic()
        torch.set_num_threads(3)
        worker = app.state.production_worker = Worker(app)
        scheduler = asyncio.create_task(worker.run())
        try:
            yield
        finally:
            worker.done.set()
            worker.wake.set()
            await scheduler
            app.state.db.engine.dispose()

    app = FastAPI(title="FabInspect AI API", version="1.0.0", lifespan=lifespan)
    app.add_middleware(RequestControls)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.origins), allow_methods=["GET", "POST"],
                       allow_headers=["Authorization", "Content-Type"], expose_headers=["X-Request-ID"])

    @app.exception_handler(StarletteHTTPException)
    def http_error(request, exc):
        return failure(request.state.request_id, exc.status_code, f"http_{exc.status_code}",
                       exc.detail if isinstance(exc.detail, str) else "Request failed.", exc.headers)

    @app.exception_handler(RequestValidationError)
    def validation_error(request, exc):
        return failure(request.state.request_id, 422, "invalid_request", "Request fields are invalid.")

    @app.exception_handler(SQLAlchemyError)
    def database_error(request, exc):
        logger.error("request_id=%s database_failure=%s", request.state.request_id, type(exc).__name__)
        return failure(request.state.request_id, 503, "database_unavailable", "Inspection could not be committed.")

    @app.exception_handler(Exception)
    def unexpected(request, exc):
        logger.error("request_id=%s server_failure=%s", request.state.request_id, type(exc).__name__)
        return failure(request.state.request_id, 500, "internal_error", "The operation could not be completed.")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/ready")
    def ready(request: Request):
        try:
            with request.app.state.db.engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            if not request.app.state.registry.describe("resnet18")["available"]:
                raise ValueError()
        except Exception:
            raise HTTPException(503, "Default model or database is unavailable.")
        return {"status": "ready"}

    app.include_router(api)
    return app


def public_user(user):
    return {"id": user.id, "username": user.username, "role": user.role, "active": user.active,
            "created": user.created}


@api.get("/limits")
def limits(request: Request, user=Depends(current_user)):
    settings = request.app.state.settings
    return {"upload_bytes": settings.upload_bytes, "request_bytes": settings.request_bytes,
            "batch_limit": settings.batch_limit, "retain_original": settings.retain_original}


@api.post("/auth/login", response_model=SessionResult)
def login_route(request: Request, credentials: Credentials):
    return login(request, credentials)


@api.post("/auth/logout", status_code=204)
def logout(request: Request, user=Depends(current_user)):
    with request.app.state.db.transaction() as session:
        session.execute(delete(Token).where(Token.digest == request.state.token_digest))
        audit(session, request, user.id, "logout", "session")
    return Response(status_code=204)


@api.get("/auth/me", response_model=UserResult)
def me(user=Depends(current_user)):
    return public_user(user)


@api.get("/users", response_model=list[UserResult])
def users(request: Request, offset: int = Query(0, ge=0, le=10000),
          limit: int = Query(25, ge=1, le=100), user=Depends(admin)):
    with request.app.state.db.sessions() as session:
        return [public_user(item) for item in session.scalars(select(User).order_by(User.username).offset(offset).limit(limit))]


@api.post("/users", status_code=201, response_model=UserResult)
def create_user(request: Request, data: UserCreate, user=Depends(admin)):
    try:
        with request.app.state.db.transaction() as session:
            account = add_user(session, data.username, data.password, data.role)
            audit(session, request, user.id, "create_user", account.id)
            return public_user(account)
    except IntegrityError:
        raise HTTPException(409, "Username already exists.")
    except ValueError as error:
        raise HTTPException(422, str(error))


@api.get("/models", response_model=list[ModelResult])
def models(request: Request, user=Depends(current_user)):
    return [request.app.state.registry.describe(model) for model in AVAILABLE_MODELS]


@api.get("/models/comparison")
def comparison(request: Request, user=Depends(current_user)):
    registry = request.app.state.registry
    return {"models": models(request, user), "matched_phase6_development": registry.research.get("evaluation"),
            "independent_test": None}


@api.get("/models/{model_id}", response_model=ModelResult)
def model_detail(request: Request, model_id: ModelId, user=Depends(current_user)):
    return request.app.state.registry.describe(model_id)


@api.post("/inspections", response_model=InspectionResult, status_code=201)
def create_inspection(request: Request, image: UploadFile = File(...), model: ModelId = Form("resnet18"),
                      localisation: bool = Form(True), mode: InspectionMode = Form("individual"),
                      localiser: Localiser = Form("patchcore"),
                      user=Depends(writer)):
    return inspect(request, user, image, "resnet18" if mode == "complete" else model,
                   render=localisation, mode=mode, localiser=localiser)


def batch_response(record, items=()):
    items = [item if isinstance(item, InspectionResult) else InspectionResult(**item) for item in items]
    categories = Counter(item.defect_type for item in items if item.defect_type)
    processed = sum(record.counts.values())
    return BatchResult(id=record.id, status=record.status, timestamp=record.created, completed=record.completed,
                       total=record.submitted, processed=processed, successful=processed-record.counts.get("HOLD", 0),
                       counts={key: record.counts.get(key, 0) for key in ("PASS", "REJECT", "HOLD")},
                       seconds=record.seconds, items=items, defect_types=dict(categories),
                       unknown_types=sum(item.classification_status == "UNKNOWN" for item in items),
                       manual_review=sum(item.manual_review_required is True for item in items))


@api.post("/inspections/batch", response_model=BatchResult, status_code=201)
def create_batch(request: Request, images: list[UploadFile] = File(...),
                 model: ModelId = Form("resnet18"), mode: InspectionMode = Form("individual"),
                 localiser: Localiser = Form("patchcore"), user=Depends(writer)):
    state = request.app.state
    if not 1 <= len(images) <= state.settings.batch_limit:
        raise HTTPException(422, "Batch size exceeds the configured limit.")
    identifier, start = str(uuid4()), perf_counter()
    with state.db.transaction() as session:
        session.add(Batch(id=identifier, operator=user.id, submitted=len(images)))
    try:
        items = [inspect(request, user, image, "resnet18" if mode == "complete" else model,
                         identifier, mode=mode, localiser=localiser) for image in images]
        with state.db.transaction() as session:
            record = session.get(Batch, identifier)
            record.status, record.completed, record.seconds = "COMPLETED", utc(), perf_counter() - start
            audit(session, request, user.id, "inspect_batch", identifier)
            return batch_response(record, items)
    except BaseException:
        try:
            with state.db.transaction() as session:
                record = session.get(Batch, identifier)
                record.status, record.completed = "INTERRUPTED", utc()
        except SQLAlchemyError:
            pass
        raise


def scoped(query, entity, user):
    return query.where(entity.operator == user.id) if user.role == "OPERATOR" else query


def filters(model: ModelId | None = None, decision: Decision | None = None,
            since: date | None = None, until: date | None = None,
            search: str | None = Query(None, max_length=180),
            order: Literal["newest", "oldest"] = "newest", mode: InspectionMode | None = None,
            defect_type: str | None = Query(None, max_length=70),
            classification_status: Literal["NOT_RUN", "NOT_APPLICABLE", "CLASSIFIED", "UNKNOWN", "UNAVAILABLE"] | None = None,
            manual_review_required: bool | None = None):
    if since and until and since > until:
        raise HTTPException(422, "Invalid date range.")
    return model, decision, since, until, search, order, mode, defect_type, classification_status, manual_review_required


def filtered(user, options):
    model, decision, since, until, search, order, mode, defect_type, classification_status, review = options
    query = scoped(select(Inspection), Inspection, user)
    if model:
        query = query.where(Inspection.model == model)
    if decision:
        query = query.where(Inspection.decision == decision)
    if since:
        query = query.where(func.substr(Inspection.created, 1, 10) >= since.isoformat())
    if until:
        query = query.where(func.substr(Inspection.created, 1, 10) <= until.isoformat())
    if search:
        query = query.where(or_(Inspection.id.contains(search, autoescape=True),
                                Inspection.filename.contains(search, autoescape=True)))
    if mode:
        query = query.where(func.coalesce(func.json_extract(Inspection.payload, "$.mode"), "individual") == mode)
    for field, value in (("defect_type", defect_type), ("classification_status", classification_status),
                         ("manual_review_required", review)):
        if value is not None:
            query = query.where(func.json_extract(Inspection.payload, "$." + field) == value)
    return query.order_by(Inspection.created.desc() if order == "newest" else Inspection.created.asc(), Inspection.id)


def owned(session, entity, identifier, user):
    result = session.scalar(scoped(select(entity).where(entity.id == str(identifier)), entity, user))
    if not result:
        raise HTTPException(404, "Record not found.")
    return result


def history_payload(session, row, user):
    operator = session.get(User, row.operator) if user.role != "VIEWER" else None
    return {**row.payload, "operator": operator.username if operator else None}


@api.get("/inspections", response_model=list[InspectionResult])
def history(request: Request, offset: int = Query(0, ge=0, le=100000), limit: int = Query(25, ge=1, le=100),
            options=Depends(filters), user=Depends(current_user)):
    with request.app.state.db.sessions() as session:
        return [history_payload(session, row, user)
                for row in session.scalars(filtered(user, options).offset(offset).limit(limit))]


@api.get("/inspections/{inspection_id}", response_model=InspectionResult)
def detail(request: Request, inspection_id: UUID, user=Depends(current_user)):
    with request.app.state.db.sessions() as session:
        return history_payload(session, owned(session, Inspection, inspection_id, user), user)


@api.get("/batches", response_model=list[BatchResult])
def batches(request: Request, offset: int = Query(0, ge=0, le=100000), limit: int = Query(25, ge=1, le=100),
            options=Depends(filters), user=Depends(current_user)):
    model, decision, since, until, search, order, mode, defect_type, classification_status, review = options
    query = scoped(select(Batch), Batch, user)
    if model or decision or search or mode or defect_type or classification_status or review is not None:
        query = query.where(Batch.id.in_(filtered(user, options).with_only_columns(Inspection.batch).order_by(None)))
    if since:
        query = query.where(func.substr(Batch.created, 1, 10) >= since.isoformat())
    if until:
        query = query.where(func.substr(Batch.created, 1, 10) <= until.isoformat())
    query = query.order_by(Batch.created.desc() if order == "newest" else Batch.created.asc(), Batch.id)
    with request.app.state.db.sessions() as session:
        return [batch_response(row) for row in session.scalars(query.offset(offset).limit(limit))]


@api.get("/batches/{batch_id}", response_model=BatchResult)
def batch_detail(request: Request, batch_id: UUID, user=Depends(current_user)):
    with request.app.state.db.sessions() as session:
        record = owned(session, Batch, batch_id, user)
        items = session.scalars(select(Inspection).where(Inspection.batch == record.id).order_by(Inspection.created, Inspection.id))
        return batch_response(record, [history_payload(session, item, user) for item in items])


@api.get("/inspections/{inspection_id}/artifacts/{kind}", response_class=FileResponse,
         responses={200: {"content": {"image/png": {}, "application/octet-stream": {}}}})
def artifact(request: Request, inspection_id: UUID,
             kind: Literal["original", "heatmap", "overlay", "raw_map"], user=Depends(current_user)):
    state = request.app.state
    with state.db.transaction() as session:
        row = owned(session, Inspection, inspection_id, user)
        production = session.execute(text("SELECT 1 FROM production_items WHERE inspection_id=:id"),
                                     {"id":row.id}).scalar()
        if production and user.role != "ADMIN" and user.id != row.operator:
            raise HTTPException(404, "Artifact unavailable.")
        name, media = ARTIFACTS[kind]
        path = state.artifacts / row.id / name
        if not row.payload.get(kind) or not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(state.artifacts):
            raise HTTPException(404, "Artifact unavailable.")
        audit(session, request, user.id, "read_artifact", row.id)
    return FileResponse(path, media_type=media, filename=name)


def spreadsheet(rows):
    fields = tuple(InspectionResult.model_fields)
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: "'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
                         else v for k, v in row.items()})
    return Response(output.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="inspections.csv"'})


@api.get("/exports/inspections.csv", response_class=Response,
         responses={200: {"content": {"text/csv": {}}}})
def export_history(request: Request, options=Depends(filters), limit: int = Query(1000, ge=1, le=5000),
                   user=Depends(current_user)):
    with request.app.state.db.transaction() as session:
        rows = [row.payload for row in session.scalars(filtered(user, options).limit(limit))]
        audit(session, request, user.id, "export", "inspection_history")
    return spreadsheet(rows)


@api.get("/exports/batches/{batch_id}.csv", response_class=Response,
         responses={200: {"content": {"text/csv": {}}}})
def export_batch(request: Request, batch_id: UUID, user=Depends(current_user)):
    with request.app.state.db.transaction() as session:
        batch = owned(session, Batch, batch_id, user)
        rows = [row.payload for row in session.scalars(select(Inspection).where(Inspection.batch == batch.id))]
        audit(session, request, user.id, "export", batch.id)
    return spreadsheet(rows)


@api.get("/analytics/decisions")
def decisions(request: Request, user=Depends(current_user)):
    query = scoped(select(Inspection.decision, func.count()).group_by(Inspection.decision), Inspection, user)
    with request.app.state.db.sessions() as session:
        counts = dict(session.execute(query).all())
    return {key: counts.get(key, 0) for key in ("PASS", "REJECT", "HOLD")}


@api.get("/analytics/latency")
def latency(request: Request, user=Depends(current_user)):
    query = scoped(select(Inspection.latency).where(Inspection.latency.is_not(None))
                   .order_by(Inspection.created.desc()).limit(5000), Inspection, user)
    with request.app.state.db.sessions() as session:
        values = list(session.scalars(query))
    return {"sample_count": len(values), "mean_seconds": float(np.mean(values)) if values else None,
            "median_seconds": float(np.median(values)) if values else None,
            "p95_seconds": float(np.percentile(values, 95)) if values else None}


@api.get("/analytics/models")
def model_usage(request: Request, user=Depends(current_user)):
    query = scoped(select(Inspection.model, func.count()).group_by(Inspection.model), Inspection, user)
    with request.app.state.db.sessions() as session:
        return dict(session.execute(query).all())


@api.get("/analytics/summary")
def summary(request: Request, user=Depends(current_user)):
    counts = decisions(request, user)
    total = sum(counts.values())
    valid = total - counts["HOLD"]
    query = scoped(select(Inspection).order_by(Inspection.created.desc()).limit(10), Inspection, user)
    day = func.substr(Inspection.created, 1, 10)
    trend = scoped(select(day, func.count()).group_by(day).order_by(day.desc()).limit(30), Inspection, user)
    timings = scoped(select(day, func.avg(Inspection.latency)).where(Inspection.latency.is_not(None))
                     .group_by(day).order_by(day.desc()).limit(30), Inspection, user)
    with request.app.state.db.sessions() as session:
        recent = [row.payload for row in session.scalars(query)]
        days = dict(session.execute(trend).all())
        latency_days = dict(session.execute(timings).all())
        category = func.json_extract(Inspection.payload, "$.defect_type")
        review = func.json_extract(Inspection.payload, "$.manual_review_required")
        classification = func.json_extract(Inspection.payload, "$.classification_status")
        categories = dict(session.execute(scoped(select(category, func.count()).where(category.is_not(None))
                                                  .group_by(category), Inspection, user)).all())
        manual_count, unknown_count, duration = session.execute(scoped(select(
            func.count().filter(review == 1), func.count().filter(classification == "UNKNOWN"),
            func.avg(func.json_extract(Inspection.payload, "$.processing_seconds"))), Inspection, user)).one()
    return {"total": total, "decisions": counts, "rejection_rate": counts["REJECT"]/valid if valid else None,
            "today_inspections": days.get(datetime.now(timezone.utc).date().isoformat(), 0),
            "throughput_unit": "inspections per UTC day", "recent": recent, "utc_day_counts": days,
            "utc_day_mean_inference_seconds": latency_days, "defect_types": categories,
            "manual_review": manual_count, "unknown_types": unknown_count, "average_processing_seconds": duration}


@api.get("/system/status")
def system(request: Request, user=Depends(admin)):
    state = request.app.state
    since = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    with state.db.sessions() as session:
        errors = session.scalar(select(func.count()).select_from(Event)
                                .where(Event.severity == "WARNING", Event.created >= since))
    return {"database": "connected", "uptime_seconds": monotonic()-state.started, "python": __import__("platform").python_version(),
            "device": "CPU", "cpu_percent": psutil.cpu_percent(), "memory_percent": psutil.virtual_memory().percent,
            "working_set_bytes": psutil.Process().memory_info().rss, "inspection_counts": decisions(request, user),
            "warnings_last_hour": errors, "models": models(request, user)}


api.include_router(research_router)
api.include_router(defect_type_router)
api.include_router(production_router)
app = create_app()





