from pathlib import Path
import unittest
from unittest.mock import patch
from uuid import uuid4

import numpy as np
import torch
from torch import nn

from ai_engine.data.preprocessing import Transform
from ai_engine.data.supervised import TensorTransform
from ai_engine.evaluation.binary import select_threshold, validation_metrics
from ai_engine.inference.supervised import FabricPredictor
from ai_engine.models.supervised import build_model
from ai_engine.training.supervised import (development_rows, load_checkpoint, run_epoch,
                                           save_checkpoint, sha256)

PROJECT = Path(__file__).resolve().parents[1]


class SupervisedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)

    def test_models_forward_loss_and_backward(self):
        for name in ("cnn", "resnet18"):
            with self.subTest(name=name):
                model = build_model(name, pretrained=False)
                model.train()
                batch = torch.randn(2, 3, 224, 224)
                logits = model(batch)
                self.assertEqual(tuple(logits.shape), (2,))
                self.assertFalse((logits.sigmoid() == logits).all())
                loss = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(2.0))(logits, torch.tensor([0., 1.]))
                loss.backward()
                self.assertTrue(torch.isfinite(loss))
                self.assertIsNotNone(next(model.head.parameters()).grad)
                if name == "resnet18":
                    self.assertFalse(model.backbone.bn1.training)
                    self.assertTrue(all(p.grad is None for p in model.backbone.parameters()))
        partial = build_model("resnet18", pretrained=False, fine_tune=True).train()
        self.assertFalse(partial.backbone.bn1.training)
        self.assertTrue(partial.backbone.layer4.training)
        self.assertTrue(all(p.requires_grad for p in partial.backbone.layer4.parameters()))

    def test_training_smoke_updates_parameters(self):
        model = build_model("cnn")
        initial = model.head[-1].weight.detach().clone()
        batch = [(torch.randn(2, 3, 32, 32), torch.tensor([0., 1.]))]
        optimizer = torch.optim.AdamW(model.parameters(), lr=.001)
        loss, accuracy, _, _ = run_epoch(model, batch, nn.BCEWithLogitsLoss(),
                                         torch.device("cpu"), optimizer=optimizer)
        self.assertTrue(np.isfinite(loss))
        self.assertIn(accuracy, (0, 0.5, 1))
        self.assertFalse(torch.equal(initial, model.head[-1].weight))

    def test_metrics_and_validation_threshold(self):
        labels, probabilities = [0, 0, 1, 1], [.1, .7, .4, .9]
        self.assertEqual(validation_metrics(labels, probabilities)["confusion_matrix"], [[1, 1], [1, 1]])
        result = validation_metrics(labels, probabilities, select_threshold(labels, probabilities))
        self.assertAlmostEqual(result["auroc"], .75)
        self.assertAlmostEqual(result["balanced_accuracy"], .75)
        self.assertTrue(0 <= result["ece_10"] <= 1)

    def test_development_read_isolation_and_validation_preprocessing(self):
        import ai_engine.training.supervised as training
        with patch.object(training, "load_manifest", wraps=training.load_manifest) as manifest:
            train, val, ids = development_rows(PROJECT, 512, 42, False)
        self.assertEqual([call.args[0].name for call in manifest.call_args_list], ["train.csv", "validation.csv"])
        self.assertEqual(set(ids), {"train", "validation"})
        self.assertEqual(len(train), 512)
        self.assertEqual(len(val), 955)
        self.assertEqual(sum(row["binary_label"] == "defective" for row in train), 418)
        self.assertEqual(len({row["texture"] for row in train}), 16)
        transform = Transform.from_config(PROJECT / "configs/phase2.json")
        source = PROJECT / val[0]["image_path"]
        expected = transform(source, partition="validation").tobytes()
        tensor = TensorTransform(transform)
        self.assertEqual(tensor(source, partition="validation").numpy().tobytes(), expected)
        self.assertEqual(tensor(source, partition="validation").numpy().tobytes(), expected)

    def test_both_trained_checkpoints_and_prediction(self):
        for name in ("cnn", "resnet18"):
            with self.subTest(name=name):
                path = PROJECT / "checkpoints" / f"{name}_best.pth"
                model, state = load_checkpoint(path)
                self.assertFalse(model.training)
                self.assertGreater(state["completed_epochs"], 0)
                self.assertFalse(state["smoke"])
                self.assertEqual(state["manifest_sha256"]["train"],
                                 sha256(PROJECT / "dataset/manifests/train.csv"))
                if name == "resnet18":
                    self.assertTrue(state["pretrained_sha256"].startswith("f37072fd"))
                _, validation, _ = development_rows(PROJECT, 32, 42, True)
                predictor = FabricPredictor(path)
                result = predictor.predict(PROJECT / validation[0]["image_path"])
                self.assertAlmostEqual(result["normal_probability"] + result["defective_probability"], 1)
                self.assertEqual(result["model"], name)
                self.assertIn(result["predicted_class"], ("normal", "defective"))
                with self.assertRaisesRegex(ValueError, "Cannot load image"):
                    predictor.predict(PROJECT / "tests/missing-image.jpg")

    def test_checkpoint_roundtrip_and_corrupt_image(self):
        model = build_model("cnn").eval()
        name = uuid4().hex
        checkpoint = PROJECT / "tests" / f".phase3-fixture-{name}.pth"
        image = checkpoint.with_suffix(".jpg")
        self.addCleanup(checkpoint.unlink, missing_ok=True)
        self.addCleanup(image.unlink, missing_ok=True)
        state = {"format_version": 1, "classes": {"normal": 0, "defective": 1},
                 "training_config": {}, "architecture": "cnn", "weights": model.state_dict(),
                 "decision_threshold": .5, "preprocessing": {"size": (32, 32)}}
        save_checkpoint(checkpoint, state)
        restored, _ = load_checkpoint(checkpoint)
        input_batch = torch.zeros(1, 3, 32, 32)
        with torch.no_grad():
            torch.testing.assert_close(restored(input_batch), model(input_batch))
        image.write_bytes(b"corrupt fabric image")
        with self.assertRaisesRegex(ValueError, "Cannot load image"):
            FabricPredictor(checkpoint).predict(image)


if __name__ == "__main__":
    unittest.main()
