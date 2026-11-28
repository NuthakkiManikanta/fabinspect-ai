import csv
from io import StringIO
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import torch

from ai_engine.evaluation.baselines import bootstrap, validation_rows, verify_frozen
from ai_engine.evaluation.benchmark import timing_summary
from ai_engine.evaluation.localisation import DecodedMask, align_for_evaluation
from ai_engine.inference.anomaly import open_predictor
from ai_engine.inference.inspection import ANOMALY, MODELS, csv_export, inspect_batch, inspect_fabric
from ai_engine.training.supervised import sha256

PROJECT = Path(__file__).resolve().parents[1]


class CP1Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)
        cls.validation = validation_rows(PROJECT)
        cls.example = (PROJECT / cls.validation[0]["image_path"]).read_bytes()

    def test_unified_recompute_and_frozen_artifact_integrity(self):
        with patch("ai_engine.evaluation.baselines.load_manifest", wraps=__import__(
                "ai_engine.evaluation.baselines", fromlist=["load_manifest"]).load_manifest) as observed:
            rows = validation_rows(PROJECT)
        self.assertEqual([call.args[0].name for call in observed.call_args_list], ["validation.csv"])
        truth, scores, models = verify_frozen(PROJECT, rows)
        actual = json.loads((PROJECT / "results/metrics/phase5/evaluation.json").read_text())
        self.assertEqual((len(truth), int(truth.sum())), (955, 82))
        self.assertEqual(set(scores), set(MODELS))
        self.assertEqual(models["resnet18"]["metrics"]["confusion_matrix"], [[791, 82], [3, 79]])
        for name, record in models.items():
            self.assertEqual(actual["models"][name]["artifact_sha256"], sha256(PROJECT / record["artifact"]))
            self.assertEqual(actual["models"][name]["threshold"], record["threshold"])
        benchmark = json.loads((PROJECT / "results/metrics/phase5/benchmark_raw.json").read_text())
        ids = [[row["sample_id"] for row in report["observations"]] for report in benchmark.values()]
        self.assertTrue(all(case == ids[0] and len(case) == 30 for case in ids))
        self.assertLessEqual(set(ids[0]), {row["sample_id"] for row in rows})

    def test_grouped_bootstrap_is_paired_and_reproducible(self):
        labels = np.array([0, 1, 0, 1, 0, 1])
        values = np.array([.15, .8, .3, .5, .7, .9])
        models = {"a": values, "b": values.copy()}
        flags = {key: score >= .5 for key, score in models.items()}
        groups = ["a", "a", "b", "b", "c", "c"]
        first = bootstrap(labels, models, flags, groups, draws=15, seed=42)
        self.assertEqual(first, bootstrap(labels, models, flags, groups, draws=15, seed=42))
        self.assertEqual(first["paired_differences"]["a_minus_b"]["auroc"], [0., 0.])
        self.assertEqual(first["groups"], 3)

    def test_benchmark_summary_and_invalid_inputs(self):
        rows = [dict(end_to_end_ms=duration, process_cpu_ms=2, preprocess_ms=1,
                     model_ms=2, postprocess_ms=0, working_set_bytes=50 * index)
                for index, duration in enumerate((3, 5, 7))]
        result = timing_summary(rows)
        self.assertAlmostEqual(result["p95_ms"], 6.8)
        self.assertEqual(result["mean_ms"], 5)
        self.assertEqual(result["peak_sampled_working_set_bytes"], 100)
        with self.assertRaises(ValueError):
            timing_summary([])
        with self.assertRaises(ValueError):
            timing_summary([dict(rows[0], end_to_end_ms=float("nan"))])

    def test_batch_csv_and_hold_on_invalid_or_missing_artifact(self):
        model = open_predictor(PROJECT / "checkpoints/cnn_best.pth")
        rows = inspect_batch([("normal.jpg", self.example), ("=invalid.jpg", b"corrupt")],
                             "cnn", lambda _: model)
        self.assertIn(rows[0]["decision"], ("PASS", "REJECT"))
        self.assertEqual(rows[1]["decision"], "HOLD")
        self.assertTrue(rows[1]["error"])
        decoded = list(csv.DictReader(StringIO(csv_export(rows))))
        self.assertEqual(decoded[1]["image"], "'=invalid.jpg")
        self.assertEqual(decoded[1]["decision"], "HOLD")

        def missing(_):
            return open_predictor(PROJECT / "checkpoints/missing.pth")

        row, _, _ = inspect_fabric("fabric.jpg", self.example, "cnn", missing)
        self.assertEqual(row["decision"], "HOLD")
        self.assertIsNone(row["predicted_class"])
        self.assertIn("FileNotFoundError", row["error"])

    def test_all_four_real_inferences_and_heatmap_availability(self):
        for name, (_, artifact) in MODELS.items():
            with self.subTest(name=name):
                predictor = open_predictor(PROJECT / "checkpoints" / artifact)
                row, preview, result = inspect_fabric("fabric.jpg", self.example, name,
                                                      lambda _: predictor, render=True)
                self.assertIn(row["decision"], ("PASS", "REJECT"), row["error"])
                self.assertEqual(result["model"], name)
                self.assertEqual(preview.size, (1024, 1024))
                self.assertEqual("heatmap" in result, name in ANOMALY)
                self.assertEqual(row["score_type"] == "Raw anomaly score", name in ANOMALY)

    def test_localisation_requires_explicit_protocol(self):
        scores = np.array([[.2, .5], [.8, .1]])
        with self.assertRaisesRegex(ValueError, "approved"):
            align_for_evaluation(scores, "synthetic.png", None, approved_protocol_id=None)
        mask = DecodedMask(np.array([[False, True], [True, False]]), np.ones((2, 2), bool), "fixture")
        truth, scores = align_for_evaluation(scores, "synthetic.png", lambda _: mask,
                                              approved_protocol_id="fixture")
        np.testing.assert_equal(truth, [False, True, True, False])
        np.testing.assert_allclose(scores, [.2, .5, .8, .1])

    def test_streamlit_import_and_live_validation_inspection(self):
        # AppTest.from_file never uses its import-time scratch directory.
        # Supply an existing path to avoid the Windows sandbox temporary ACL issue.
        with patch("tempfile.TemporaryDirectory", return_value=SimpleNamespace(name=str(PROJECT / "tests"))):
            from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=50).run()
        self.assertFalse(app.exception)
        self.assertIn("Inspection overview", [heading.value for heading in app.header])
        app = app.sidebar.radio[0].set_value("Fabric inspection").run()
        self.assertFalse(app.exception)
        app = app.button(key="inspection_inspect").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.success or app.warning)
        self.assertIn("Uncalibrated classifier score", [metric.label for metric in app.metric])
        app = app.sidebar.radio[0].set_value("Batch inspection").run()
        self.assertFalse(app.exception)
        app = next(button for button in app.button if button.label == "Inspect Batch").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(next(x.value for x in app.metric if x.label == "Inspected"), "2")


if __name__ == "__main__":
    unittest.main()
