"""Build and audit the provisional eight-class development subset."""
import csv
from collections import Counter
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.fft import rfft2, irfft2
from scipy.ndimage import gaussian_filter

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "results" / "evidence"
LABELS = {"D2": "Bad Edge", "D3": "Scratch", "D4": "Knot Yarn", "D5": "Broken Warp",
          "D6": "Wrong Draw", "D9": "Backfold", "D10": "Repair Mark", "D12": "Dirty"}
EXPECTED = {"train": [72, 53, 48, 21, 17, 42, 29, 41], "validation": [12, 11, 9, 4, 3, 9, 6, 10]}
LIMIT = .82


def candidates(split):
    import re
    if split not in EXPECTED:
        raise ValueError("Only development partitions are permitted")
    with (ROOT / f"dataset/manifests/{split}.csv").open(newline="", encoding="utf-8-sig") as stream:
        rows = []
        for row in csv.DictReader(stream):
            label = LABELS.get(row["defect_code"])
            if row["binary_label"] == "defective" and label and row["caption_defect_name"].casefold() == label.casefold():
                text = (ROOT / row["caption_path"]).read_text(encoding="utf-8-sig")
                match = re.search(r"of type (.+?), characterized as", text, re.I)
                if row["partition"] != split or not match or match[1].casefold() != label.casefold():
                    raise ValueError(f"Caption or partition mismatch for {row['sample_id']}")
                rows.append({**row, "target": label})
    if counts(rows) != dict(zip(LABELS.values(), EXPECTED[split], strict=True)):
        raise ValueError(f"Unexpected candidate counts for {split}")
    return rows


def counts(rows):
    found = Counter(row["target"] for row in rows)
    return {label: found[label] for label in LABELS.values()}


def signature(row):
    with Image.open(ROOT / row["image_path"]) as image:
        gray = np.asarray(image.convert("L").resize((128, 128), Image.Resampling.LANCZOS), dtype=np.float32)
    detail = gray - gaussian_filter(gray, 2)
    return rfft2(detail / max(float(np.linalg.norm(detail)), 1e-8), s=(256, 256))


def similarity(first, second):
    corr = irfft2(first * second.conj(), s=(256, 256))
    shifts = np.r_[0:33, 224:256]
    return float(corr[np.ix_(shifts, shifts)].max())


def audit():
    training, validation = (candidates(split) for split in EXPECTED)
    signatures = {r["sample_id"]: signature(r) for r in training + validation}
    excluded_groups = set()
    observations = []
    screened = 0
    for tr in training:
        for va in validation:
            same_metadata = (tr["sha256"] == va["sha256"] or tr["related_group"] == va["related_group"]
                             or bool(tr["source_group"] and tr["source_group"] == va["source_group"]))
            if tr["texture"] != va["texture"] and not same_metadata:
                continue
            score = similarity(signatures[tr["sample_id"]], signatures[va["sample_id"]])
            screened += 1
            if score >= LIMIT or same_metadata or (tr["target"] == va["target"] == "Backfold"):
                observations.append({"train": tr["sample_id"], "validation": va["sample_id"],
                                     "score": round(score, 5), "metadata_match": same_metadata})
            if score >= LIMIT or same_metadata:
                excluded_groups.add(tr["related_group"])
    retained = [r for r in training if r["related_group"] not in excluded_groups]
    evidence = {"method": "128 px grayscale high-pass normalized cross-correlation, zero padded, shifts <=32 px",
                "screened_pairs": screened, "threshold": LIMIT, "candidate_counts": dict(zip(EXPECTED, map(counts, (training, validation)))),
                "retained_counts": dict(zip(EXPECTED, map(counts, (retained, validation)))),
                "excluded_train": sorted(r["sample_id"] for r in training if r["related_group"] in excluded_groups),
                "observations": sorted(observations, key=lambda row: -row["score"])}
    (EVIDENCE / "phase9-partition-audit.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
    print({key: evidence[key] for key in ("screened_pairs", "retained_counts", "excluded_train")}, flush=True)
    print(evidence["observations"][:15], flush=True)
    return retained, validation


if __name__ == "__main__":
    audit()
