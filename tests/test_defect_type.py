import json
from pathlib import Path
import unittest
from io import BytesIO
from unittest.mock import patch

from PIL import Image

from ai_engine.inference.defect_type import CHECKPOINT, CLASSES, Predictor, policy
from scripts.phase9_data import EVIDENCE, ROOT, candidates, counts


class DefectTypeTests(unittest.TestCase):
    def test_category_mapping_and_split(self):
        self.assertEqual(len(CLASSES), 8)
        self.assertNotIn("Normal", CLASSES)
        train, val = candidates("train"), candidates("validation")
        self.assertEqual((len(train), len(val)), (323, 64))
        self.assertEqual({row["caption_defect_name"] for row in train if row["defect_code"] == "D2"}, {"bad edge"})
        audit = json.loads((EVIDENCE / "phase9-partition-audit.json").read_text())
        retained = [r for r in train if r["sample_id"] not in audit["excluded_train"]]
        self.assertEqual(counts(retained), audit["retained_counts"]["train"])
        for key in ("sample_id", "related_group", "sha256"):
            self.assertFalse({r[key] for r in retained} & {r[key] for r in val})

    def test_abstention(self):
        scores = [.4,.3,.1,.04,.04,.04,.04,.04]
        self.assertEqual(policy(scores, 0, .6), (None, "UNKNOWN"))
        self.assertEqual(policy(scores, 0, None), (None, "UNKNOWN"))
        self.assertEqual(policy(scores, 0, .4), ("Bad Edge", "CLASSIFIED"))

    def test_rejects_malformed_mapping(self):
        with patch("ai_engine.inference.defect_type.torch.load",return_value={"threshold":.5,"classes":["incorrect"]}):
            with self.assertRaises(ValueError):
                Predictor(Path("unused"))

    def test_real_checkpoint_and_formats(self):
        self.assertTrue(CHECKPOINT.is_file())
        predictor = Predictor()
        row = candidates("validation")[0]
        data = (ROOT / row["image_path"]).read_bytes()
        jpeg = predictor.predict(data)
        self.assertEqual(set(jpeg["scores"]), set(CLASSES))
        self.assertAlmostEqual(sum(jpeg["scores"].values()), 1, places=6)
        with Image.open(BytesIO(data)) as source:
            output = BytesIO()
            source.save(output, format="PNG")
        png = predictor.predict(output.getvalue())
        self.assertEqual(jpeg["category"], png["category"])
        self.assertEqual(jpeg["scores"], png["scores"])
        self.assertEqual(predictor.predict(b"invalid")["status"], "INVALID_IMAGE")
