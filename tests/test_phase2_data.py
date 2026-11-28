import csv
from hashlib import sha256
import json
from pathlib import Path
import random
import unittest
from uuid import uuid4

from PIL import Image

from ai_engine.data.preprocessing import Transform, batches, class_weights, load_manifest, load_rgb
from scripts.prepare_phase2 import assign, groups, write_manifest

PROJECT = Path(__file__).resolve().parents[1]
MANIFESTS = PROJECT / "dataset/manifests"


class PartitionTests(unittest.TestCase):
    def fixture_path(self, suffix):
        path = PROJECT / "tests" / f".phase2-fixture-{uuid4().hex}{suffix}"
        self.addCleanup(path.unlink, missing_ok=True)
        return path

    @classmethod
    def setUpClass(cls):
        cls.splits = {
            partition: load_manifest(MANIFESTS / "langfabric.csv", PROJECT, partition)
            for partition in ("train", "validation", "test")
        }
        with (MANIFESTS / "langfabric.csv").open(newline="", encoding="utf-8") as stream:
            cls.rows = list(csv.DictReader(stream))

    def test_full_inventory_labels_and_partitions(self):
        self.assertEqual(len(self.rows), 6384)
        self.assertEqual(sum(row["binary_label"] == "normal" for row in self.rows), 5794)
        ids, hashes, related = set(), {}, {}
        partitions = {}
        for split, rows in self.splits.items():
            with (MANIFESTS / f"{split}.csv").open(newline="", encoding="utf-8") as stream:
                self.assertEqual(rows, list(csv.DictReader(stream)))
            self.assertEqual({row["texture"] for row in rows}, {f"T{i}" for i in range(1, 17)})
            self.assertLess(abs(len(rows) / len(self.rows) - (0.7 if split == "train" else 0.15)), 0.025)
            partitions[split] = {row["sample_id"] for row in rows}
            self.assertFalse(ids.intersection(partitions[split]))
            ids.update(partitions[split])
            for row in rows:
                self.assertEqual(hashes.setdefault(row["sha256"], split), split)
                self.assertEqual(related.setdefault(row["related_group"], split), split)
                self.assertEqual((row["width"], row["height"]), ("1024", "1024"))
                for field in ("image_path", "caption_path", "mask_path"):
                    if row[field]:
                        self.assertTrue((PROJECT / row[field]).is_file())
                if row["defect_code"] == "D2":
                    self.assertIn("conflicting_defect_code", row["annotation_status"])
        self.assertEqual(ids, {row["sample_id"] for row in self.rows})
        pairs = json.loads((PROJECT / "results/metrics/phase2_related_pairs.json").read_text())
        by_id = {row["sample_id"]: row["partition"] for row in self.rows}
        for field in ("visual_links", "overlap_links"):
            for first, second, _ in pairs[field]:
                self.assertEqual(by_id[first], by_id[second])

    def test_reproducible_assignment(self):
        desired = {row["sample_id"]: row["partition"] for row in self.rows}
        shuffled = list(reversed(self.rows))
        assign(shuffled, [0.7, 0.15, 0.15], 42)
        self.assertEqual({row["sample_id"]: row["partition"] for row in shuffled}, desired)

    def test_grouping_keeps_exact_visual_and_tile_links(self):
        rows = [{"sample_id": sample, "sha256": digest} for sample, digest in
                (("a", "same"), ("b", "same"), ("c", "other"), ("d", "third"))]
        preview = Image.effect_noise((32, 32), 48).convert("RGB")
        evidence = groups(rows, {"b": preview, "c": preview.copy()}, {"c": {b"a", b"b"}, "d": {b"a", b"b"}})
        self.assertEqual({row["related_group"] for row in rows}, {"a"})
        self.assertEqual(len(evidence["exact_groups"]), 1)
        self.assertEqual(len(evidence["visual_links"]), 1)
        self.assertEqual(len(evidence["overlap_links"]), 1)

    def test_normal_only_reference(self):
        expected = load_manifest(MANIFESTS / "langfabric.csv", PROJECT, "train", normal_only=True)
        actual = load_manifest(MANIFESTS / "anomaly_train.csv", PROJECT, "train", normal_only=True)
        self.assertEqual(expected, actual)
        self.assertEqual({row["binary_label"] for row in actual}, {"normal"})
        with self.assertRaises(ValueError):
            load_manifest(MANIFESTS / "langfabric.csv", PROJECT, "validation", normal_only=True)

    def test_manifest_rejects_wrong_folder_label(self):
        row = dict(self.rows[0])
        row["image_path"] = row["image_path"].replace("/normal/", "/wrong/").replace("/defect/", "/wrong/")
        path = self.fixture_path(".csv")
        write_manifest(path, [row])
        with self.assertRaisesRegex(ValueError, "Folder label mismatch"):
            load_manifest(path, PROJECT, row["partition"])

    def test_tensor_batch_labels_and_preservation(self):
        rows = [next(row for row in self.splits["train"] if row["binary_label"] == label)
                for label in ("normal", "defective")]
        first = PROJECT / rows[0]["image_path"]
        before = sha256(first.read_bytes()).hexdigest()
        image = load_rgb(first)
        self.assertEqual(image.mode, "RGB")
        tensor, labels = next(batches(rows, PROJECT, Transform(), partition="train", batch_size=2))
        self.assertEqual(tensor.shape, (2, 3, 224, 224))
        self.assertEqual(tensor.format, "f")
        self.assertEqual(set(labels), {0, 1})
        self.assertEqual(before, rows[0]["sha256"])
        self.assertEqual(before, sha256(first.read_bytes()).hexdigest())

    def test_augmentation_training_only(self):
        row = self.splits["train"][0]
        path = PROJECT / row["image_path"]
        transform = Transform(size=(18, 12), horizontal_flip_probability=1, brightness_jitter=0)
        base = transform(path).tobytes()
        self.assertEqual(transform(path, partition="validation", rng=random.Random(5)).tobytes(), base)
        self.assertEqual(transform(path, partition="test", rng=random.Random(5)).tobytes(), base)
        self.assertNotEqual(transform(path, partition="train", rng=random.Random(5)).tobytes(), base)
        with self.assertRaises(ValueError):
            next(batches(self.splits["validation"][:1], PROJECT, transform, partition="validation", augment=True))

    def test_weights_and_weighted_sampler(self):
        self.assertGreater(class_weights(self.splits["train"])[1], class_weights(self.splits["train"])[0])
        with self.assertRaises(ValueError):
            class_weights(self.splits["test"])
        rows = [next(row for row in self.splits["train"] if row["binary_label"] == label)
                for label in ("normal", "defective")]
        options = dict(partition="train", sampling="weighted", seed=9)
        transform = Transform(size=(8, 8))
        a, labels_a = next(batches(rows, PROJECT, transform, **options))
        b, labels_b = next(batches(rows, PROJECT, transform, **options))
        self.assertEqual((a.tobytes(), labels_a), (b.tobytes(), labels_b))
        with self.assertRaises(ValueError):
            next(batches(self.splits["validation"][:1], PROJECT, transform, partition="validation", sampling="weighted"))

    def test_missing_and_corrupt_images(self):
        path = self.fixture_path(".jpg")
        with self.assertRaisesRegex(ValueError, "Cannot load image"):
            load_rgb(path)
        path.write_bytes(b"not an image")
        with self.assertRaisesRegex(ValueError, "Cannot load image"):
            load_rgb(path)


if __name__ == "__main__":
    unittest.main()
