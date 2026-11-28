"""Reusable, image-only combined inspection with authoritative binary decisions."""
from time import perf_counter
import logging

from ai_engine.inference.defect_type import NAME, UNKNOWN, VERSION
from ai_engine.inference.inspection import decode_image
from ai_engine.inference.response import CLASSIFIER, SCORE_LABELS, normalize_prediction

DETECTOR = "resnet18"
ANNOTATIONS = "Provisional LangFabric captions, Phase 9; independent expert review pending."
LOCALISERS = {"patchcore": "PatchCore", "enhanced_patchcore": "Enhanced PatchCore (research)"}
logger = logging.getLogger(__name__)


def complete(content, load_model, load_classifier, localiser="patchcore"):
    """Return a persisted-record patch, decoded preview and optional map assets."""
    fields = {"mode": "complete", "decision": "HOLD", "detection_model": "Binary ResNet18",
              "classification_status": "NOT_RUN", "localisation_status": "NOT_RUN",
              "manual_review_required": True, "recommended_action": "Retry with a valid image or inspect the fabric manually.",
              "secondary_errors": []}
    try:
        preview = decode_image(content)
    except (OSError, ValueError):
        fields.update(error_code="invalid_image", error_message="Choose a complete JPEG or PNG within the upload limits.")
        return fields, None, {}

    started = perf_counter()
    try:
        detector, version, _ = load_model(DETECTOR)
        raw = normalize_prediction(detector.predict(preview), DETECTOR, CLASSIFIER)
    except Exception:
        logger.exception("Primary fabric detection failed")
        fields.update(error_code="detection_failed", error_message="Binary detection could not produce a valid result.",
                      detection_seconds=perf_counter() - started)
        return fields, preview, {}
    condition = raw["predicted_class"]
    fields.update(model_version=version, predicted_class=condition, score=raw["score"],
                  threshold=raw["decision_threshold"], score_type=SCORE_LABELS[CLASSIFIER],
                  defective_probability=raw.get("defective_probability"), inference_seconds=raw["inference_seconds"],
                  detection_seconds=perf_counter() - started)
    if condition == "normal":
        fields.update(decision="PASS", classification_status="NOT_APPLICABLE", localisation_status="NOT_REQUIRED",
                      manual_review_required=False, recommended_action="Continue the normal quality-control workflow.")
        return fields, preview, {}

    fields.update(decision="REJECT", classification_model=NAME, classification_model_version=VERSION,
                  annotation_provenance=ANNOTATIONS, experimental_classification=True,
                  localisation_model=LOCALISERS[localiser],
                  recommended_action="Segregate the fabric and perform a manual quality inspection.")
    started = perf_counter()
    try:
        classifier = load_classifier()
        if classifier is None:
            raise RuntimeError("Defect type checkpoint unavailable")
        result = classifier.predict_image(preview)
        if result["status"] not in {"CLASSIFIED", "UNKNOWN"}:
            raise ValueError("Invalid secondary classification result")
        fields.update(defect_type=result["category"], classification_status=result["status"],
                      classification_score=result["score"], classification_score_type=result["score_type"],
                      classification_threshold=result["threshold"],
                      classification_message=UNKNOWN if result["status"] == "UNKNOWN" else None)
    except Exception:
        logger.exception("Defect type classification unavailable")
        fields.update(classification_status="UNAVAILABLE", classification_message="Defect type classification unavailable.")
        fields["secondary_errors"].append("Defect type classification unavailable.")
    finally:
        fields["classification_seconds"] = perf_counter() - started

    started = perf_counter()
    visuals = {}
    try:
        anomaly, version, _ = load_model(localiser)
        fields["localisation_model_version"] = version
        output = anomaly.predict(preview, render=True)
        visuals = {key: output[source] for key, source in
                   (("heatmap", "heatmap"), ("overlay", "overlay"), ("raw_map", "raw_spatial_map"))}
        if any(value is None for value in visuals.values()):
            raise ValueError("Incomplete localisation")
        fields.update(localisation_status="AVAILABLE", localisation_available=True,
                      regions=output.get("candidate_regions", []))
    except Exception:
        logger.exception("Fabric localisation unavailable")
        fields["localisation_status"] = "UNAVAILABLE"
        fields["secondary_errors"].append("Defect localisation unavailable.")
        visuals = {}
    finally:
        fields["localisation_seconds"] = perf_counter() - started
    return fields, preview, visuals
