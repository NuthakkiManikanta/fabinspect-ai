"""Read-only CPU preprocessing for exploratory binary classification."""

from array import array
import csv
from dataclasses import dataclass
import json
from pathlib import Path
import random
import re

from PIL import Image, ImageEnhance, ImageOps

LABELS = {"normal": 0, "defective": 1}
SPLITS = ("train", "validation", "test")
FIELDS = (
    "sample_id", "image_path", "binary_label", "texture", "defect_code",
    "caption_defect_name", "mask_path", "caption_path", "width", "height",
    "sha256", "source_group", "annotation_status", "related_group", "partition",
)


def load_manifest(path, project, partition, *, normal_only=False):
    if partition not in SPLITS:
        raise ValueError(f"Unknown partition: {partition}")
    if normal_only and partition != "train":
        raise ValueError("Anomaly reference images must come from training")
    raw = (project / "dataset/raw").resolve()
    seen = set()
    rows = []
    with Path(path).open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(FIELDS):
            raise ValueError("Invalid manifest schema")
        for row in reader:
            sample = row["sample_id"]
            label = row["binary_label"]
            group = row["related_group"]
            digest = row["sha256"]
            if (None in row or not sample or sample in seen or label not in LABELS or
                    row["partition"] not in SPLITS or not group or
                    not all(re.fullmatch(r"[1-9][0-9]*", row[key] or "")
                            for key in ("width", "height")) or
                    not re.fullmatch(r"[0-9a-f]{64}", digest or "")):
                raise ValueError(f"Invalid manifest record: {sample}")
            seen.add(sample)
            for field in ("image_path", "caption_path", "mask_path"):
                value = row[field]
                if field == "mask_path" and not value and label == "normal":
                    continue
                if not value:
                    raise ValueError(f"Missing {field} for {sample}")
                relative = Path(value)
                if relative.is_absolute() or not (project / relative).resolve().is_relative_to(raw):
                    raise ValueError(f"Unsafe {field} for {sample}")
            folder = "normal" if label == "normal" else "defect"
            if Path(row["image_path"]).parent.name != folder:
                raise ValueError(f"Folder label mismatch for {sample}")
            if row["partition"] == partition and (not normal_only or label == "normal"):
                rows.append(row)
    return rows


def load_rgb(path):
    if isinstance(path, Image.Image):
        return path if path.mode == 'RGB' else path.convert('RGB')
    try:
        with Image.open(path) as image:
            return image.convert("RGB")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise ValueError(f"Cannot load image {path}: {exc}") from exc


@dataclass(frozen=True)
class Transform:
    size: tuple = (224, 224)
    mean: tuple = (0.485, 0.456, 0.406)
    std: tuple = (0.229, 0.224, 0.225)
    horizontal_flip_probability: float = 0.5
    brightness_jitter: float = 0.1

    @classmethod
    def from_config(cls, path):
        options = json.loads(Path(path).read_text(encoding="utf-8"))["transform"]
        for field in ("size", "mean", "std"):
            options[field] = tuple(options[field])
        return cls(**options)

    def __post_init__(self):
        if (len(self.size) != 2 or min(self.size) < 1 or len(self.mean) != 3 or
                len(self.std) != 3 or min(self.std) <= 0 or
                not 0 <= self.horizontal_flip_probability <= 1 or
                not 0 <= self.brightness_jitter <= 1):
            raise ValueError("Invalid preprocessing configuration")

    def prepare_rgb(self, path, *, partition="inference", rng=None):
        if partition not in (*SPLITS, "inference"):
            raise ValueError(f"Unknown transform partition: {partition}")
        image = load_rgb(path).resize(self.size, Image.Resampling.BILINEAR)
        if partition == "train" and rng is not None:
            if rng.random() < self.horizontal_flip_probability:
                image = ImageOps.mirror(image)
            if self.brightness_jitter:
                factor = rng.uniform(1 - self.brightness_jitter, 1 + self.brightness_jitter)
                image = ImageEnhance.Brightness(image).enhance(factor)
        return image

    def __call__(self, path, *, partition="inference", rng=None):
        image = self.prepare_rgb(path, partition=partition, rng=rng)
        pixels = array("f")
        for channel, mean, std in zip(image.split(), self.mean, self.std, strict=True):
            lookup = [(value / 255 - mean) / std for value in range(256)]
            pixels.extend(lookup[value] for value in channel.tobytes())
        return memoryview(pixels).cast("B").cast("f", (3, *self.size[::-1]))


def _training_counts(rows):
    if not rows or any(row["partition"] != "train" for row in rows):
        raise ValueError("Class balancing requires training rows only")
    counts = {label: 0 for label in LABELS}
    for row in rows:
        counts[row["binary_label"]] += 1
    if not all(counts.values()):
        raise ValueError("Class balancing requires both binary labels")
    return counts


def class_weights(rows):
    counts = _training_counts(rows)
    return tuple(len(rows) / (len(LABELS) * counts[label]) for label in LABELS)


def batches(rows, project, transform, *, partition, batch_size=16, augment=False,
            sampling="uniform", seed=42, epoch=0):
    """Yield contiguous float32 NCHW memoryviews and matching integer labels."""
    if (partition not in SPLITS or batch_size < 1 or
            any(row["partition"] != partition for row in rows)):
        raise ValueError("Invalid batch partition or size")
    if sampling not in ("uniform", "weighted"):
        raise ValueError(f"Unknown sampling method: {sampling}")
    if partition != "train" and (augment or sampling != "uniform"):
        raise ValueError("Augmentation and weighted sampling require training data")
    rng = random.Random(f"{seed}:{epoch}")
    selected = list(rows)
    if sampling == "weighted":
        weights = class_weights(rows)
        selected = rng.choices(rows, [weights[LABELS[row["binary_label"]]] for row in rows], k=len(rows))
    elif partition == "train":
        rng.shuffle(selected)
    for start in range(0, len(selected), batch_size):
        batch = selected[start:start + batch_size]
        data = bytearray()
        labels = []
        for row in batch:
            image = transform(project / row["image_path"], partition=partition,
                              rng=rng if augment else None)
            data.extend(image.cast("B"))
            labels.append(LABELS[row["binary_label"]])
        shape = (len(batch), 3, *transform.size[::-1])
        yield memoryview(data).cast("f", shape), tuple(labels)

