"""Read-only checkpoint registry and transactional inspection service."""
from hashlib import file_digest
import json
import re
from threading import Lock, Semaphore
from time import perf_counter, time
from uuid import uuid4

import numpy as np
from sqlalchemy import update

from ai_engine.inference.anomaly import open_predictor
from ai_engine.inference.inspection import ANOMALY, AVAILABLE_MODELS, ENHANCED, inspect_fabric
from backend.config import PROJECT
from backend.complete_inspection import complete
from backend.defect_types import predictor as defect_predictor
from backend.database import Batch, Event, Inspection, utc
from backend.schemas import InspectionResult
from backend.security import audit

ARTIFACTS = {"original": ("original.png", "image/png"), "heatmap": ("heatmap.png", "image/png"),
             "overlay": ("overlay.png", "image/png"), "raw_map": ("raw.npy", "application/octet-stream")}


class Registry:
    def __init__(self, root=PROJECT):
        self.root = root
        self.cache = {}
        self.lock = Lock()
        path = root / "results/metrics/phase5/evaluation.json"
        self.baselines = json.loads(path.read_text(encoding="utf-8"))["models"] if path.is_file() else {}
        path = root / "results/metrics/phase6/research.json"
        self.research = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

    def load(self, model):
        path = self.root / "checkpoints" / AVAILABLE_MODELS[model][1]
        with self.lock:
            stat = path.stat()
            key = (stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
            if model in self.cache and self.cache[model][0] == key:
                return self.cache[model][1:]
            expected = (self.research.get("artifact_sha256") if model == ENHANCED
                        else self.baselines.get(model, {}).get("artifact_sha256"))
            with path.open("rb") as stream:
                version = file_digest(stream, "sha256").hexdigest()
            if not expected or version != expected:
                raise ValueError("Unverified checkpoint")
            predictor = open_predictor(path)
            anomaly = model in ANOMALY or model == ENHANCED
            state = predictor.state if anomaly else predictor.metadata
            identity = state["anomaly_model"] if anomaly else state["architecture"]
            expected_threshold = (self.research.get("thresholds", {}).get(model) if model == ENHANCED
                                  else self.baselines.get(model, {}).get("threshold"))
            if identity != model or state["decision_threshold"] != expected_threshold:
                raise ValueError("Checkpoint identity or threshold mismatch")
            self.cache[model] = key, predictor, version, state
            return predictor, version, state

    def describe(self, model):
        anomaly = model in ANOMALY or model == ENHANCED
        record = self.baselines.get(model, {})
        metrics = self.research.get("evaluation", {}).get(model) if model == ENHANCED else record.get("metrics")
        row = {"id": model, "name": AVAILABLE_MODELS[model][0], "category": "anomaly" if anomaly else "classifier",
               "model_version": "phase6" if model == ENHANCED else "phase4" if anomaly else "phase3",
               "available": False, "default": model == "resnet18", "artifact_sha256": None,
               "threshold": None, "localisation": anomaly, "calibrated": False,
               "score_type": "raw anomaly score" if anomaly else "uncalibrated classifier probability",
               "validation": metrics, "evidence_set": ("Phase 6 grouped development evaluation" if model == ENHANCED
                                                      else "Phase 5 development validation"),
               "limitations": ("Research candidate missed preliminary AUROC and latency targets; exploratory maps"
                               if model == ENHANCED else "Exploratory maps; RGB mask protocol pending" if anomaly
                               else "Uncalibrated image classification")}
        try:
            _, version, state = self.load(model)
        except Exception:
            return row
        row.update(available=True, artifact_sha256=version, threshold=state["decision_threshold"],
                   calibrated=bool(state.get("calibration")))
        return row


def filename(value):
    base = (value or "upload").replace("\\", "/").rsplit("/", 1)[-1]
    return re.sub(r"[\x00-\x1f\x7f]", "_", base)[:180] or "upload"


def recover(db):
    with db.transaction() as session:
        session.execute(update(Batch).where(Batch.status == "PROCESSING").values(
            status="INTERRUPTED", completed=utc()))


def remove_artifacts(paths):
    for path in paths:
        path.unlink(missing_ok=True)
    if paths and paths[0].parent.is_dir() and not any(paths[0].parent.iterdir()):
        paths[0].parent.rmdir()


def store_visuals(app, identifier, visuals, created):
    directory = app.artifacts / identifier
    directory.mkdir()
    links = {}
    for key, value in visuals.items():
        path = directory / ARTIFACTS[key][0]
        created.append(path)
        if key == "raw_map":
            np.save(path, value, allow_pickle=False)
        else:
            value.save(path, format="PNG", compress_level=1)
        links[key] = f"/api/v1/inspections/{identifier}/artifacts/{key}"
    return links


def inspect(request, user, upload, model, batch=None, *, render=True, mode="individual", localiser="patchcore", on_commit=None, retain_original=False):
    start = perf_counter()
    app = request.app.state
    settings = app.settings
    identifier = str(uuid4())
    payload = dict(id=identifier, request_id=request.state.request_id, timestamp=utc(),
                   filename=filename(upload.filename), model=model, decision="HOLD")
    preview = result = None
    created = []
    try:
        data = upload.file.read(settings.upload_bytes + 1)
        if mode == "complete":
            combined, preview, visuals = complete(data if len(data) <= settings.upload_bytes else b"",
                                                  app.registry.load, defect_predictor, localiser)
            payload.update(combined)
            if (settings.retain_original or retain_original) and preview is not None and payload["decision"] != "HOLD":
                visuals["original"] = preview
            if visuals:
                try:
                    payload.update(store_visuals(app, identifier, visuals, created))
                except (OSError, ValueError):
                    try:
                        remove_artifacts(created)
                    except OSError:
                        pass
                    created.clear()
                    payload["secondary_errors"].append("Visual artifacts could not be stored.")
                    if payload["decision"] == "REJECT":
                        payload.update(localisation_available=False, localisation_status="UNAVAILABLE", regions=[])
        elif not data or len(data) > settings.upload_bytes:
            payload.update(error_code="invalid_size", error_message="Image size is empty or exceeds the limit.")
        else:
            try:
                predictor, version, _ = app.registry.load(model)
            except Exception:
                predictor = None
                payload.update(error_code="model_unavailable", error_message="The requested model could not load.")
            if predictor:
                payload["model_version"] = version
                row, preview, result = inspect_fabric(payload["filename"], data, model, lambda _: predictor,
                                                      render=render and (model in ANOMALY or model == ENHANCED),
                                                      timings=True)
                if row["decision"] == "HOLD":
                    invalid = preview is None
                    payload.update(error_code="invalid_image" if invalid else "inference_failed",
                                   error_message="Invalid or unsupported image." if invalid else "Inference could not produce a valid decision.")
                else:
                    payload.update({key: row[key] for key in ("decision", "score", "score_type", "threshold",
                                                               "predicted_class", "inference_seconds")})
                    for key in ("defective_probability", "calibrated_defective_probability"):
                        payload[key] = row.get(key)
                    payload["timings"] = result.get("timings")
                    visuals = {}
                    if settings.retain_original:
                        visuals["original"] = preview
                    if result.get("heatmap") is not None:
                        visuals.update(heatmap=result["heatmap"], overlay=result["overlay"], raw_map=result["raw_spatial_map"])
                        payload.update(localisation_available=True, regions=result.get("candidate_regions", []))
                    if visuals:
                        try:
                            payload.update(store_visuals(app, identifier, visuals, created))
                        except OSError:
                            try:
                                remove_artifacts(created)
                            except OSError:
                                pass
                            created.clear()
                            payload = {key: payload[key] for key in
                                       ("id", "request_id", "timestamp", "filename", "model", "model_version")}
                            payload.update(decision="HOLD", error_code="artifact_storage_failed",
                                           error_message="Inspection artifacts could not be stored.")
        payload["processing_seconds"] = perf_counter() - start
        row = InspectionResult(**payload)
        database_start = perf_counter()
        with app.db.transaction() as session:
            entry = Inspection(id=row.id, batch=batch, operator=user.id, created=row.timestamp,
                                   filename=row.filename, model=row.model, decision=row.decision,
                                   latency=row.inference_seconds, payload=row.model_dump())
            session.add(entry)
            if batch:
                record = session.get(Batch, batch)
                counts = dict(record.counts)
                counts[row.decision] = counts.get(row.decision, 0) + 1
                record.counts = counts
            audit(session, request, user.id, "inspect", row.id, row.decision)
            session.add(Event(request=row.request_id, type="inspection", severity="WARNING" if row.error_code or row.secondary_errors else "INFO",
                              model=row.model, details={"decision": row.decision, "error": row.error_code,
                                                        "inference_seconds": row.inference_seconds}))
            if mode == "complete":
                session.flush()
                row.database_seconds = perf_counter() - database_start
                row.processing_seconds = perf_counter() - start
                entry.payload = row.model_dump()
            if on_commit is not None:
                on_commit(session, row)
        if mode != "complete":
            row.database_seconds = perf_counter() - database_start
            row.processing_seconds = perf_counter() - start
        return row
    except BaseException:
        try:
            remove_artifacts(created)
        except OSError:
            pass
        raise


def cleanup_artifacts(db, directory, days):
    """Remove expired or orphaned generated files; retained records keep their decisions."""
    import uuid
    cutoff = time() - days * 86400
    with db.transaction() as session:
        for folder in directory.iterdir():
            try:
                is_id = str(uuid.UUID(folder.name)) == folder.name
            except ValueError:
                is_id = False
            if not is_id or not folder.is_dir() or folder.is_symlink() or folder.stat().st_mtime >= cutoff:
                continue
            record = session.get(Inspection, folder.name)
            for name, _ in ARTIFACTS.values():
                (folder / name).unlink(missing_ok=True)
            if not any(folder.iterdir()):
                folder.rmdir()
            if record:
                record.payload = {**record.payload, **dict.fromkeys(ARTIFACTS),
                                  "localisation_available": False, "regions": [],
                                  **({"localisation_status": "UNAVAILABLE"} if record.payload.get("localisation_status") == "AVAILABLE" else {})}



