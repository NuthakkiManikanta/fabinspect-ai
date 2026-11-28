"""Regression coverage for stale predictor classes and five real inference artifacts."""
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image
import torch

from ai_engine.inference.anomaly import open_predictor
from ai_engine.inference.inspection import ANOMALY, AVAILABLE_MODELS, ENHANCED, csv_export, inspect_batch, inspect_fabric, validation_samples
from ai_engine.inference.response import ANOMALY_SCORE, CLASSIFIER

PROJECT = Path(__file__).resolve().parents[1]


class InferenceContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)
        rows = validation_samples(PROJECT)
        cls.samples = [row for label in ("normal", "defective")
                       for row in [row for row in rows if row["binary_label"] == label][:3]]
        cls.jpeg = (PROJECT / cls.samples[0]["image_path"]).read_bytes()

    def test_legacy_anomaly_payload_without_probability_or_class_identity(self):
        payload = {"model": "patchcore", "raw_anomaly_score": 3., "decision_threshold": 2.,
                   "predicted_class": "defective", "inference_seconds": .1}
        predictor = SimpleNamespace(predict=lambda _: payload)
        row, _, result = inspect_fabric("legacy.jpg", self.jpeg, "patchcore", lambda _: predictor)
        self.assertEqual(row["decision"], "REJECT")
        self.assertEqual(result["score_kind"], ANOMALY_SCORE)
        self.assertNotIn("defective_probability", result)

    def test_score_only_probability_optional_and_inconsistent_predictions_hold(self):
        payload = {"model": "cnn", "score": .1, "score_kind": CLASSIFIER,
                   "decision_threshold": .4, "predicted_class": "normal", "inference_seconds": .1}
        predictor = SimpleNamespace(predict=lambda _: payload)
        row, _, result = inspect_fabric("score.jpg", self.jpeg, "cnn", lambda _: predictor)
        self.assertEqual(row["decision"], "PASS")
        self.assertNotIn("defective_probability", result)
        for invalid in ({"predicted_class": "defective"}, {"score": float("nan")},
                        {"defective_probability": .9}, {"score_kind": ANOMALY_SCORE}):
            with self.subTest(invalid=invalid), self.assertLogs("ai_engine.inference.inspection", level="ERROR"):
                predictor.predict = lambda _: {**payload, **invalid}
                self.assertEqual(inspect_fabric("score.jpg", self.jpeg, "cnn", lambda _: predictor)[0]["decision"], "HOLD")

    def test_five_models_on_six_validation_images_in_jpeg_and_png(self):
        records = []
        inputs = []
        for sample in self.samples:
            jpeg = (PROJECT / sample["image_path"]).read_bytes()
            with Image.open(BytesIO(jpeg)) as image:
                png = BytesIO()
                image.save(png, format="PNG")
            inputs.extend((sample, fmt, data) for fmt, data in (("jpeg", jpeg), ("png", png.getvalue())))
        for model, (_, filename) in AVAILABLE_MODELS.items():
            predictor = open_predictor(PROJECT / "checkpoints" / filename)
            get = lambda _: predictor
            anomaly = model in ANOMALY or model == ENHANCED
            threshold = (predictor.state if anomaly else predictor.metadata)["decision_threshold"]
            for sample, fmt, data in inputs:
                with self.subTest(model=model, sample=sample["sample_id"], fmt=fmt):
                    name = sample["sample_id"] + "." + fmt
                    row, preview, result = inspect_fabric(name, data, model, get, render=True)
                    self.assertIn(row["decision"], ("PASS", "REJECT"), row["error"])
                    self.assertEqual(row["threshold"], threshold)
                    self.assertEqual(row["decision"], "REJECT" if row["score"] >= threshold else "PASS")
                    self.assertEqual(result["score_kind"], ANOMALY_SCORE if anomaly else CLASSIFIER)
                    self.assertEqual("defective_probability" in result, not anomaly)
                    self.assertEqual("calibrated_defective_probability" in result,
                                     anomaly and bool(predictor.state.get("calibration")))
                    self.assertEqual("heatmap" in result, anomaly)
                    if anomaly:
                        self.assertEqual(result["heatmap"].size, preview.size)
                        self.assertEqual(result["overlay"].size, preview.size)
                    records.append({**row, "sample_id": sample["sample_id"], "actual_label": sample["binary_label"],
                                    "format": fmt, "prediction_keys": sorted(result)})
            with self.assertLogs("ai_engine.inference.inspection", level="ERROR"):
                batch = inspect_batch([(f"{s['sample_id']}.{fmt}", data) for s, fmt, data in inputs]
                                      + [("invalid.jpg", b"bad bytes")], model, get)
            decoded = list(csv.DictReader(StringIO(csv_export(batch))))
            self.assertEqual([row["decision"] for row in decoded[:-1]],
                             [row["decision"] for row in records if row["model"] == model])
            self.assertEqual(decoded[-1]["decision"], "HOLD")
            self.assertEqual(bool(decoded[0]["defective_probability"]), not anomaly)
        (PROJECT / "results/evidence/inference-audit.json").write_text(
            json.dumps(records, indent=2) + "\n", encoding="utf-8")

    def test_streamlit_jpeg_png_uploads_localisation_batch_and_hold(self):
        with patch("tempfile.TemporaryDirectory", return_value=SimpleNamespace(name=str(PROJECT / "tests"))):
            from streamlit.testing.v1 import AppTest
        png = BytesIO()
        with Image.open(BytesIO(self.jpeg)) as image:
            image.save(png, format="PNG")
        jpg_file = ("fabric.jpg", self.jpeg, "image/jpeg")
        png_file = ("fabric.png", png.getvalue(), "image/png")
        invalid = ("invalid.jpg", b"not an image", "image/jpeg")
        app = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=45).run()
        app = app.sidebar.radio[0].set_value("Fabric inspection").run()
        app = app.radio(key="inspection_source").set_value("Upload image").run()
        for model in AVAILABLE_MODELS:
            option = jpg_file if model in ("cnn", "patchcore") else png_file
            app = app.selectbox(key="inspection_model").set_value(model).run()
            app = app.file_uploader(key="inspection_upload").set_value(option).run()
            app = app.button(key="inspection_inspect").click().run()
            self.assertFalse(app.exception)
            self.assertIn(app.session_state["inspection_result"][0]["decision"], ("PASS", "REJECT"))
        app = app.sidebar.radio[0].set_value("Defect localisation").run()
        app = app.radio(key="localisation_source").set_value("Upload image").run()
        for model in ("patchcore", "padim", ENHANCED):
            app = app.selectbox(key="localisation_model").set_value(model).run()
            app = app.file_uploader(key="localisation_upload").set_value(png_file).run()
            app = app.button(key="localisation_inspect").click().run()
            self.assertFalse(app.exception)
            self.assertIn("overlay", app.session_state["localisation_result"][2])
        app = app.sidebar.radio[0].set_value("Batch inspection").run()
        app = app.radio(key="batch_source").set_value("Upload images").run()
        app = app.file_uploader(key="batch_upload").set_value([jpg_file, png_file, invalid]).run()
        app = next(button for button in app.button if button.label == "Inspect Batch").click().run()
        self.assertFalse(app.exception)
        self.assertEqual([row["decision"] for row in app.session_state["batch_results"]][-1], "HOLD")
        self.assertEqual(len(app.session_state["batch_results"]), 3)
        self.assertTrue(any(button.label == "Download inspection CSV" for button in app.get("download_button")))
        for page in ("Dashboard", "Model comparison", "Dataset and research"):
            app = app.sidebar.radio[0].set_value(page).run()
            self.assertFalse(app.exception)


if __name__ == "__main__":
    unittest.main()
