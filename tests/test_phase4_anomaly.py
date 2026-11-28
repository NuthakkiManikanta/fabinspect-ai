import json
from pathlib import Path
import unittest
from unittest.mock import patch
from uuid import uuid4

import numpy as np
from PIL import Image
import torch

from ai_engine.inference.anomaly import AnomalyPredictor, open_predictor
from ai_engine.models.anomaly import (GaussianMoments, SpatialBackbone, coreset, mahalanobis,
                                     nearest_distances, padim_embeddings, patch_embeddings)
from ai_engine.training.anomaly import check_reference, development_data, fit
from ai_engine.training.supervised import save_checkpoint

PROJECT = Path(__file__).resolve().parents[1]


class AnomalyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)
        cls.config = json.loads((PROJECT / "configs/phase4.json").read_text())
        cls.reference, cls.validation, _ = development_data(PROJECT, cls.config, True)

    def test_spatial_backbone_and_embeddings(self):
        model = SpatialBackbone(None)
        self.assertFalse(model.training)
        self.assertTrue(all(not p.requires_grad for p in model.parameters()))
        with torch.no_grad():
            layers = model(torch.zeros(2, 3, 224, 224))
            self.assertEqual([tuple(t.shape) for t in layers],
                             [(2, 64, 56, 56), (2, 128, 28, 28), (2, 256, 14, 14)])
            self.assertEqual(patch_embeddings(layers).shape, (2, 28, 28, 384))
            self.assertEqual(padim_embeddings(layers, torch.tensor([0, 64, 192])).shape, (2, 56, 56, 3))

    def test_only_normal_reference_and_development_manifest_access(self):
        import ai_engine.training.anomaly as module
        with patch.object(module, "load_manifest", wraps=module.load_manifest) as observed:
            training, validation, hashes = development_data(PROJECT, self.config, True)
        self.assertEqual([call.args[0].name for call in observed.call_args_list],
                         ["anomaly_train.csv", "validation.csv"])
        self.assertEqual({row["binary_label"] for row in training}, {"normal"})
        self.assertEqual({row["partition"] for row in validation}, {"validation"})
        self.assertEqual(set(hashes), {"normal_reference", "validation"})
        with self.assertRaisesRegex(ValueError, "normal training"):
            check_reference([training[0], dict(training[1], binary_label="defective")])
        with self.assertRaisesRegex(ValueError, "Defective"):
            fit(SpatialBackbone(None), [(torch.zeros(2, 3, 32, 32), torch.tensor([0, 1]))],
                2, self.config)

    def test_coreset_and_chunked_nearest_neighbour_oracle(self):
        candidates = torch.arange(32, dtype=torch.float32).reshape(16, 2)
        first, indices = coreset(candidates, 8, 3, 42)
        second, repeat = coreset(candidates, 8, 3, 42)
        self.assertEqual(len(set(indices.tolist())), 8)
        torch.testing.assert_close(first, second)
        torch.testing.assert_close(indices, repeat)
        query = torch.tensor([[[0., 0.], [3., 4.], [10., 4.]]])
        bank = torch.tensor([[0., 0.], [6., 8.]])
        distances = nearest_distances(query, bank, query_chunk=1, bank_chunk=1)
        torch.testing.assert_close(distances, torch.tensor([[0., 5., np.sqrt(32)]], dtype=torch.float32))

    def test_gaussian_regularisation_and_mahalanobis_oracle(self):
        fitter = GaussianMoments()
        fitter.update(torch.tensor([[[[0., 2.]]], [[[2., 2.]]]]))
        fitter.update(torch.tensor([[[[4., 2.]]]]))
        mean, cholesky = fitter.finalize(1.)
        torch.testing.assert_close(mean, torch.tensor([[2., 2.]]))
        torch.testing.assert_close(cholesky @ cholesky.mT, torch.tensor([[[5., 0.], [0., 1.]]]))
        distances = mahalanobis(torch.tensor([[[[2., 5.]]], [[[2., 2.]]]]), mean, cholesky)
        torch.testing.assert_close(distances.flatten(), torch.tensor([3., 0.]))

    def test_fit_constructs_both_finite_references(self):
        config = {**self.config,
                  "patchcore": {**self.config["patchcore"], "candidates_per_image": 2, "coreset_size": 4},
                  "padim": {**self.config["padim"], "embedding_dims": 3}}
        batches = [(torch.rand(3, 3, 64, 64), torch.zeros(3))]
        fitted, timing = fit(SpatialBackbone(None), batches, 3, config)
        self.assertEqual(fitted["patchcore"]["bank"].shape, (4, 384))
        self.assertEqual(fitted["patchcore"]["candidate_count"], 6)
        self.assertEqual(fitted["padim"]["cholesky"].shape, (256, 3, 3))
        self.assertTrue(torch.isfinite(fitted["padim"]["cholesky"]).all())
        self.assertGreater(timing["shared"], 0)

    def test_fitted_artifacts_inference_and_heatmap_geometry(self):
        source = PROJECT / self.validation[0]["image_path"]
        fixture = PROJECT / "tests" / f".phase4-fixture-{uuid4().hex}.png"
        self.addCleanup(fixture.unlink, missing_ok=True)
        with Image.open(source) as original:
            original.resize((90, 47)).save(fixture)
        for name, grid in (("patchcore", (28, 28)), ("padim", (56, 56))):
            with self.subTest(name=name):
                model = open_predictor(PROJECT / f"checkpoints/{name}_baseline.pth")
                self.assertIsInstance(model, AnomalyPredictor)
                self.assertEqual(model.state["reference_sample_count"], 4073)
                result = model.predict(fixture)
                self.assertTrue(np.isfinite(result["raw_anomaly_score"]))
                self.assertTrue(np.isfinite(result["raw_spatial_map"]).all())
                self.assertEqual(result["spatial_grid"].shape, grid)
                self.assertEqual(result["raw_spatial_map"].shape, (47, 90))
                for field in ("original_image", "heatmap", "overlay"):
                    self.assertEqual(result[field].size, (90, 47))
                self.assertIn(result["predicted_class"], ("normal", "defective"))
                with self.assertRaisesRegex(ValueError, "Cannot load image"):
                    model.predict(fixture.with_suffix(".missing"))
        fixture.write_bytes(b"corrupt image")
        with self.assertRaisesRegex(ValueError, "Cannot load image"):
            model.predict(fixture)

    def test_artifact_save_and_reload_without_fitting(self):
        original = PROJECT / "checkpoints/patchcore_baseline.pth"
        fixture = PROJECT / "tests" / f".phase4-fixture-{uuid4().hex}.pth"
        self.addCleanup(fixture.unlink, missing_ok=True)
        data = torch.load(original, map_location="cpu", weights_only=True)
        save_checkpoint(fixture, data)
        model = open_predictor(fixture)
        torch.testing.assert_close(model.state["parameters"]["bank"], data["parameters"]["bank"])


if __name__ == "__main__":
    unittest.main()
