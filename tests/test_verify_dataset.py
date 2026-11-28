import shutil
from uuid import uuid4
from pathlib import Path
import unittest

from PIL import Image
from scripts.verify_dataset import audit, inventory


class DatasetVerificationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path.cwd() / f".audit-fixture-{uuid4().hex}"
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / "defect").mkdir()

    def image(self, name="T1-D1-001.jpg", size=(10, 8)):
        path = self.root / "defect" / name
        Image.new("RGB", size).save(path)
        return path

    def mask(self, size=(10, 8)):
        image = Image.new("L", size)
        image.putpixel((0, 0), 255)
        image.save(self.root / "defect/T1-D1-001.png")

    def run_audit(self):
        return audit(self.root, inventory(self.root))

    def test_valid_pair(self):
        self.image()
        self.mask()
        (self.root / "defect/T1-D1-001.txt").write_text(
            "texture 1 contains one region of type dirty, characterized as small", encoding="utf-8"
        )
        report = self.run_audit()
        self.assertEqual(report["totals"]["image"], 1)
        self.assertEqual(report["totals"]["mask"], 1)
        self.assertEqual(report["issue_counts"], {})

    def test_corrupted(self):
        self.image().write_bytes(b"invalid JPEG")
        (self.root / "defect/T1-D1-001.png").write_bytes(b"invalid PNG")
        report = self.run_audit()
        self.assertEqual(report["issue_counts"]["corrupted_images"], 1)
        self.assertEqual(report["issue_counts"]["corrupted_masks"], 1)

    def test_duplicates(self):
        original = self.image()
        self.image("T1-D1-002.jpg").write_bytes(original.read_bytes())
        groups = list(self.run_audit()["duplicate_groups"].values())
        self.assertEqual(len(groups), 1)
        self.assertEqual(len(groups[0]), 2)

    def test_missing_annotations(self):
        self.image()
        counts = self.run_audit()["issue_counts"]
        self.assertEqual(counts["missing_masks"], 1)
        self.assertEqual(counts["missing_captions"], 1)

    def test_mask_dimensions(self):
        self.image()
        self.mask((9, 8))
        self.assertEqual(self.run_audit()["issue_counts"]["mask_dimension_mismatches"], 1)


if __name__ == "__main__":
    unittest.main()

