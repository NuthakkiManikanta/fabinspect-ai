"""Inspection orchestration for the local CP1 demonstration."""
import csv
from io import BytesIO, StringIO
from inspect import signature
import logging

from PIL import Image

from ai_engine.data.preprocessing import load_manifest
from ai_engine.inference.response import ANOMALY_SCORE, CLASSIFIER, SCORE_LABELS, normalize_prediction

MODELS = {
    "cnn": ("Custom CNN", "cnn_best.pth"),
    "resnet18": ("ResNet18", "resnet18_best.pth"),
    "patchcore": ("PatchCore", "patchcore_baseline.pth"),
    "padim": ("PaDiM", "padim_baseline.pth"),
}
ANOMALY = {"patchcore", "padim"}
ENHANCED = "enhanced_patchcore"
AVAILABLE_MODELS = {**MODELS, ENHANCED: ("Enhanced PatchCore", "enhanced_patchcore.pth")}


def loadable_models(registry, get_predictor):
    """Return registered IDs whose checkpoints load with matching model identities."""
    available = []
    for model in registry:
        try:
            predictor = get_predictor(model)
            identifier = getattr(predictor, "name", None)
            if identifier is None:
                identifier = predictor.metadata["architecture"]
            if identifier == model:
                available.append(model)
        except Exception:
            # Unavailable checkpoints are excluded from the selector.
            continue
    return available
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 12_000_000
CSV_FIELDS = ("image", "model", "decision", "predicted_class", "score_type", "score",
              "threshold", "defective_probability", "calibrated_defective_probability",
              "inference_seconds", "error")


def validation_samples(project):
    return load_manifest(project / "dataset/manifests/validation.csv", project, "validation")


def decode_image(data):
    if not data or len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("Choose a nonempty image up to 10 MB.")
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG")) as image:
            if image.format not in {"JPEG", "PNG"}:
                raise ValueError("Use a JPEG or PNG image.")
            if image.width * image.height > MAX_PIXELS:
                raise ValueError("Use an image of at most 12 megapixels.")
            image.verify()
        with Image.open(BytesIO(data), formats=("JPEG", "PNG")) as image:
            return image.convert("RGB")
    except (OSError, SyntaxError, Image.DecompressionBombError) as error:
        raise ValueError("The file could not be decoded as a complete JPEG or PNG.") from error


def inspect_fabric(name, data, model, get_predictor, *, render=False, timings=False):
    """Return HOLD whenever loading, decoding or inference cannot yield a valid decision."""
    row = dict(image=name, model=model, decision="HOLD", predicted_class=None,
               score_type=None, score=None, threshold=None, inference_seconds=None, error=None)
    preview = None
    try:
        preview = decode_image(data)
        predictor = get_predictor(model)
        stream = BytesIO(data)
        predict = predictor.predict
        parameters = signature(predict).parameters
        options = {key: value for key, value in (("render", render), ("timings", timings))
                   if key in parameters}
        kind = ANOMALY_SCORE if model in ANOMALY or model == ENHANCED else CLASSIFIER
        prediction = normalize_prediction(predict(stream, **options), model, kind)
        label = prediction["predicted_class"]
        row.update(decision="REJECT" if label == "defective" else "PASS",
                   predicted_class=label, score_type=SCORE_LABELS[kind], score=prediction["score"],
                   threshold=prediction["decision_threshold"], inference_seconds=prediction["inference_seconds"])
        for field in ("defective_probability", "calibrated_defective_probability"):
            if field in prediction:
                row[field] = prediction[field]
        return row, preview, prediction
    except Exception as error:
        logging.getLogger(__name__).exception("Inspection failed for model %s", model)
        row["error"] = f"{type(error).__name__}: {error}"
        return row, preview, None


def inspect_batch(items, model, get_predictor):
    return [inspect_fabric(name, data, model, get_predictor)[0] for name, data in items]


def csv_export(rows):
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, CSV_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        values = {key: ("'" + value if isinstance(value, str) and
                        value.lstrip().startswith(("=", "+", "-", "@")) else value)
                  for key, value in row.items()}
        writer.writerow(values)
    return stream.getvalue()


def image_png(image):
    output = BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()
