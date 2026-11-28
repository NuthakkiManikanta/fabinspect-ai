"""Shared numeric response contract for classifiers and anomaly detectors."""
import math

CLASSIFIER = "classifier_probability"
ANOMALY_SCORE = "raw_anomaly_score"
SCORE_LABELS = {CLASSIFIER: "Uncalibrated classifier score", ANOMALY_SCORE: "Raw anomaly score"}


def response(model, checkpoint, kind, score, threshold):
    if (kind not in SCORE_LABELS or not math.isfinite(score) or not math.isfinite(threshold) or
            (kind == CLASSIFIER and not 0 <= score <= 1)):
        raise ValueError("Invalid model score or decision threshold")
    return {"model": model, "checkpoint": checkpoint, "score_kind": kind, "score": score,
            "decision_threshold": threshold,
            "predicted_class": "defective" if score >= threshold else "normal"}


def normalize_prediction(payload, model, expected_kind):
    """Adapt legacy dictionaries without converting anomaly scores into probabilities."""
    kind = payload.get("score_kind", expected_kind)
    legacy_key = "defective_probability" if kind == CLASSIFIER else "raw_anomaly_score"
    score = payload.get("score", payload.get(legacy_key))
    threshold = payload.get("decision_threshold")
    if kind != expected_kind or payload.get("model") != model or score is None or threshold is None:
        raise ValueError("Prediction is missing its model identity, decision score or threshold")
    if payload.get(legacy_key) is not None and payload[legacy_key] != score:
        raise ValueError("Prediction contains conflicting decision scores")
    canonical = response(model, payload.get("checkpoint"), kind, score, threshold)
    elapsed = payload.get("inference_seconds")
    if (elapsed is None or not math.isfinite(elapsed) or elapsed < 0 or
            payload.get("predicted_class") != canonical["predicted_class"]):
        raise ValueError("Prediction has an invalid duration or inconsistent decision")
    result = {**payload, **canonical}
    for name in ("defective_probability", "normal_probability", "calibrated_defective_probability"):
        value = result.get(name)
        if value is None or not math.isfinite(value) or not 0 <= value <= 1:
            result.pop(name, None)
    if kind == ANOMALY_SCORE:
        result.pop("defective_probability", None)
        result.pop("normal_probability", None)
    return result
