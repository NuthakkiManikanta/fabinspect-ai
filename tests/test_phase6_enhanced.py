import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import uuid4

import numpy as np
from PIL import Image
import torch

from ai_engine.evaluation.baselines import validation_rows
from ai_engine.inference.anomaly import open_predictor
from ai_engine.inference.inspection import (AVAILABLE_MODELS, ENHANCED, inspect_batch, inspect_fabric,
                                            loadable_models)
from ai_engine.models.anomaly import SpatialBackbone
from ai_engine.models.enhanced import (FeatureStream, embedding_parameters, fuse, gabor_descriptors,
                                      gabor_kernels, image_scores, lbp_histograms)
from ai_engine.training.enhanced import (calibrate, calibration_report, fit_variants, probabilities,
                                        reference_subset, split_development)
from ai_engine.training.supervised import save_checkpoint, sha256

PROJECT = Path(__file__).resolve().parents[1]


class EnhancedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)
        cls.config = json.loads((PROJECT / "configs/phase6.json").read_text())
        cls.rows = validation_rows(PROJECT)

    def test_multiscale_alignment_and_reflected_border(self):
        maps = (torch.zeros(1, 64, 8, 8), torch.zeros(1, 128, 4, 4), torch.zeros(1, 256, 2, 2))
        maps[0][..., 0, :] = 1
        settings = {**self.config["defaults"], "layers": [1, 2, 3], "grid": 8}
        stream = FeatureStream(maps, torch.zeros(1, 3, 32, 32))
        reflected = stream.feature_groups({**settings, "border": "reflect"})["deep"]
        bounded = stream.feature_groups(settings)["deep"]
        self.assertEqual(reflected.shape, (1, 8, 8, 448))
        self.assertGreater(float(reflected[0, :2, 4, 0].amax()), 0)
        self.assertEqual(float(reflected[0, -1, 4, 0]), 0)
        self.assertFalse(torch.equal(reflected, bounded))

    def test_lbp_and_directional_gabor(self):
        grey = torch.zeros(2, 1, 32, 32)
        grey[1, :, :, ::4] = 1
        histogram = lbp_histograms(grey, (8, 8))
        self.assertEqual(histogram.shape, (2, 10, 8, 8))
        torch.testing.assert_close(histogram.sum(1), torch.ones(2, 8, 8))
        self.assertTrue(histogram[0, 8].eq(1).all())
        filters = gabor_kernels([4, 8], 4)
        values = gabor_descriptors(grey, filters, (8, 8))
        self.assertEqual(values.shape, (2, 8, 8, 8))
        self.assertGreater(float(values[1].amax()), 0)
        torch.testing.assert_close(values[0], torch.zeros_like(values[0]))
        self.assertGreater(float(values[1].mean((1, 2)).std()), 0)

    def test_fusion_training_scaling_and_aggregation(self):
        config = {**self.config["defaults"], "texture": ["lbp"], "deep_dims": 4}
        source = {"deep": torch.randn(24, 12), "lbp": torch.randn(24, 10)}
        params = embedding_parameters(source, config, torch.Generator().manual_seed(42))
        values = fuse(source, params, config)
        self.assertEqual(values.shape, (24, 14))
        torch.testing.assert_close(values.mean(0), torch.zeros(14), atol=1e-6, rtol=0)
        maps = torch.tensor([[[1., 4.], [2., 8.]]])
        self.assertEqual(float(image_scores(maps, config)[0]), 8.)
        self.assertEqual(float(image_scores(maps, {**config, "score": "top", "top_fraction": .5})[0]), 6.)

    def test_normal_only_and_group_isolation(self):
        roles = split_development(self.rows, [.50, .22, .28], 42)
        self.assertEqual(roles, split_development(self.rows, [.50, .22, .28], 42))
        seen = set()
        for identifiers in roles.values():
            groups = {self.rows[index]["related_group"] for index in identifiers}
            self.assertFalse(seen & groups)
            seen.update(groups)
        self.assertEqual(sum(map(len, roles.values())), 955)
        self.assertTrue(all(row["partition"] == "validation" for row in self.rows))
        with self.assertRaisesRegex(ValueError, "normal"):
            reference_subset([dict(self.rows[0], partition="train", binary_label="defective")], 2, 42)
        settings = {"x": {**self.config["defaults"], "grid": 4, "bank_size": 2, "deep_dims": 4}}
        with self.assertRaisesRegex(ValueError, "normal"):
            fit_variants(SpatialBackbone(None), [(torch.randn(2, 3, 64, 64), torch.tensor([0, 1]))],
                         settings, self.config)

    def test_calibrator_uses_calibration_indices_only(self):
        labels = np.tile([0, 1], 25)
        scores = labels.astype(float) + np.linspace(-.3, .3, len(labels))
        indices = list(range(24))
        groups = [str(index) for index in range(len(labels))]
        fitted = calibrate(scores, labels, indices, groups)
        alternative = scores.copy()
        alternative[24:] += 10
        self.assertEqual(fitted, calibrate(alternative, labels, indices, groups))
        self.assertIsNone(calibrate(scores, labels, indices[:8], groups))
        predicted = probabilities(scores[24:], fitted)
        self.assertTrue((np.isfinite(predicted) & (predicted >= 0) & (predicted <= 1)).all())
        report = calibration_report(predicted, labels[24:], .5)
        self.assertEqual(report["count"], 26)
        self.assertLess(report["brier"], .25)

    def test_frozen_hashes_and_evidence_isolation(self):
        freeze = json.loads((PROJECT / "results/metrics/phase5/evaluation.json").read_text())
        for record in freeze["models"].values():
            self.assertEqual(sha256(PROJECT / record["artifact"]), record["artifact_sha256"])
        design = json.loads((PROJECT / "results/metrics/phase6/development_design.json").read_text())
        self.assertEqual({value for role in design["roles"].values() for value in role},
                         {row["sample_id"] for row in self.rows})
        self.assertEqual(set(design["manifest_sha256"]), {"normal_reference", "validation"})

    def test_artifact_roundtrip_heatmaps_and_batch_hold(self):
        artifact = PROJECT / "checkpoints/enhanced_patchcore.pth"
        state = torch.load(artifact, map_location="cpu", weights_only=True)
        self.assertEqual(state["reference_sample_count"], 4073)
        fixture = PROJECT / "tests" / f".phase6-fixture-{uuid4().hex}.pth"
        self.addCleanup(fixture.unlink, missing_ok=True)
        save_checkpoint(fixture, state)
        predictor = open_predictor(fixture)
        source = PROJECT / self.rows[0]["image_path"]
        image = predictor.predict(source)
        self.assertEqual(image["model"], ENHANCED)
        self.assertTrue(np.isfinite(image["raw_spatial_map"]).all())
        with Image.open(source) as original:
            self.assertEqual(image["heatmap"].size, original.size)
        self.assertEqual(image["spatial_grid"].shape, (state["scoring_config"]["grid"],) * 2)
        data = source.read_bytes()
        results = inspect_batch([("valid.jpg", data), ("broken.jpg", b"bad")], ENHANCED, lambda _: predictor)
        self.assertIn(results[0]["decision"], ("PASS", "REJECT"))
        self.assertEqual(results[1]["decision"], "HOLD")
        result = inspect_fabric("valid.jpg", data, ENHANCED, lambda _: predictor, render=True)[2]
        self.assertEqual("calibrated_defective_probability" in result, state["calibration"] is not None)

    def test_five_model_application_runs_enhanced_inspection(self):
        with patch("tempfile.TemporaryDirectory", return_value=SimpleNamespace(name=str(PROJECT / "tests"))):
            from streamlit.testing.v1 import AppTest
        app = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=45).run()
        self.assertFalse(app.exception)
        app = app.sidebar.radio[0].set_value("Fabric inspection").run()
        selector = app.selectbox(key="inspection_model")
        self.assertEqual(len(selector.options), len(AVAILABLE_MODELS))
        app = selector.set_value(ENHANCED).run()
        app = app.button(key="inspection_inspect").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(app.success or app.warning)
        self.assertIn("Raw anomaly score", [entry.label for entry in app.metric])

    def test_selector_registry_excludes_missing_corrupt_and_mismatched_models(self):
        def load(name):
            if name == "missing":
                raise FileNotFoundError(name)
            if name == "corrupt":
                raise ValueError(name)
            return SimpleNamespace(metadata={"architecture": "cnn"})

        self.assertEqual(loadable_models(["cnn", "missing", "corrupt", "resnet18"], load), ["cnn"])


if __name__ == "__main__":
    unittest.main()
