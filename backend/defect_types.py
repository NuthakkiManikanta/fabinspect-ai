"""Authenticated experimental defect-type classification API."""
from functools import lru_cache
import logging
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel

from ai_engine.inference.defect_type import CHECKPOINT, CLASSES, NAME, VERSION, Predictor
from backend.security import current_user, roles

router = APIRouter(prefix="/defect-types")
writer = roles("ADMIN", "OPERATOR")
logger = logging.getLogger("uvicorn.error")


class Classification(BaseModel):
    category: str | None
    status: Literal["CLASSIFIED", "UNKNOWN", "INVALID_IMAGE"]
    score: float | None
    scores: dict[str, float] | None
    score_type: str
    threshold: float | None
    message: str | None
    model: str
    version: str
    inference_seconds: float


@lru_cache(maxsize=1)
def load_checkpoint(modified, size):
    return Predictor()


def predictor():
    try:
        stat = CHECKPOINT.stat()
        return load_checkpoint(stat.st_mtime_ns, stat.st_size)
    except (OSError, RuntimeError, ValueError, KeyError):
        logger.warning("Experimental defect classification checkpoint unavailable", exc_info=True)
        return None


@router.get("")
def metadata(user=Depends(current_user)):
    return {"name": NAME, "version": VERSION, "classes": CLASSES,
            "available": predictor() is not None, "provisional": True}


@router.post("", response_model=Classification)
def classify(request: Request, image: UploadFile = File(...), user=Depends(writer)):
    limit = request.app.state.settings.upload_bytes
    data = image.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, "Image exceeds the configured upload limit.")
    model = predictor()
    if model is None:
        raise HTTPException(503, "Experimental defect type classifier is unavailable.")
    return model.predict(data)
