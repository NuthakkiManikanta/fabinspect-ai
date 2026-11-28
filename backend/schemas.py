"""Wire contracts consumed by the future local UI."""
from typing import Literal

from pydantic import BaseModel, Field


class InspectionResult(BaseModel):
    id: str
    request_id: str
    timestamp: str
    filename: str
    mode: Literal["individual", "complete"] = "individual"
    detection_model: str | None = None
    detection_seconds: float | None = None
    defect_type: str | None = None
    classification_status: Literal["NOT_RUN", "NOT_APPLICABLE", "CLASSIFIED", "UNKNOWN", "UNAVAILABLE"] | None = None
    classification_model: str | None = None
    classification_model_version: str | None = None
    classification_score: float | None = None
    classification_score_type: str | None = None
    classification_threshold: float | None = None
    classification_message: str | None = None
    classification_seconds: float | None = None
    annotation_provenance: str | None = None
    experimental_classification: bool = False
    localisation_model: str | None = None
    localisation_model_version: str | None = None
    localisation_status: Literal["NOT_RUN", "NOT_REQUIRED", "AVAILABLE", "UNAVAILABLE"] | None = None
    localisation_seconds: float | None = None
    manual_review_required: bool | None = None
    recommended_action: str | None = None
    secondary_errors: list[str] = Field(default_factory=list)
    operator: str | None = None
    model: str
    model_version: str | None = None
    predicted_class: Literal["normal", "defective"] | None = None
    decision: Literal["PASS", "REJECT", "HOLD"]
    score: float | None = None
    score_type: str | None = None
    threshold: float | None = None
    defective_probability: float | None = Field(default=None, ge=0, le=1)
    calibrated_defective_probability: float | None = Field(default=None, ge=0, le=1)
    localisation_available: bool = False
    original: str | None = None
    heatmap: str | None = None
    overlay: str | None = None
    raw_map: str | None = None
    regions: list[dict] = Field(default_factory=list)
    inference_seconds: float | None = None
    timings: dict[str, float] | None = None
    processing_seconds: float
    database_seconds: float | None = None
    error_code: str | None = None
    error_message: str | None = None


class BatchResult(BaseModel):
    id: str
    status: Literal["PROCESSING", "COMPLETED", "INTERRUPTED"]
    timestamp: str
    completed: str | None
    total: int
    processed: int
    successful: int
    counts: dict[str, int]
    seconds: float | None
    unknown_types: int = 0
    manual_review: int = 0
    defect_types: dict[str, int] = Field(default_factory=dict)
    items: list[InspectionResult] = Field(default_factory=list)


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=12, max_length=256)
    role: Literal["ADMIN", "OPERATOR", "VIEWER"]


class UserResult(BaseModel):
    id: str
    username: str
    role: Literal["ADMIN", "OPERATOR", "VIEWER"]
    active: bool
    created: str


class SessionResult(BaseModel):
    access_token: str
    token_type: Literal["bearer"]
    expires_in: int


class ModelResult(BaseModel):
    id: str
    name: str
    category: Literal["classifier", "anomaly"]
    model_version: str
    available: bool
    default: bool
    artifact_sha256: str | None
    threshold: float | None
    localisation: bool
    calibrated: bool
    score_type: str
    validation: dict | None
    evidence_set: str
    limitations: str


class ErrorDetails(BaseModel):
    code: str
    message: str


class ErrorResult(BaseModel):
    request_id: str
    error: ErrorDetails

