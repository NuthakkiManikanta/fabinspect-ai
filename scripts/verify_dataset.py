import argparse
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import sys

from PIL import Image

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}
SPLIT_NAMES = {"train", "training", "test", "testing", "val", "validation", "dev", "holdout", "acceptance"}


def inventory(root):
    records = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            with path.open("rb") as stream:
                records[path.relative_to(root).as_posix()] = file_digest(stream, "sha256").hexdigest()
    return records


def audit(root, hashes):
    issues = defaultdict(list)
    totals = Counter()
    formats = Counter()
    sizes = Counter()
    textures = Counter()
    defects = Counter()
    groups = defaultdict(list)
    samples = defaultdict(lambda: defaultdict(list))
    split_dirs = set()
    mask_encodings = Counter()

    def decode(rel, role):
        try:
            with Image.open(root / rel) as image:
                image.verify()
            with Image.open(root / rel) as image:
                image.load()
                if role == "mask":
                    colors = image.getcolors(maxcolors=256)
                    mask_encodings[f"{image.mode}:{None if colors is None else len(colors)}"] += 1
                    if colors is not None and len(colors) == 1:
                        issues["constant_masks"].append(rel)
                else:
                    formats[image.format] += 1
                    sizes[f"{image.width}x{image.height}"] += 1
                return image.size
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
            issues[f"corrupted_{role}s"].append({"path": rel, "error": str(error)})

    for rel in hashes:
        path = Path(rel)
        lineage = [part.lower() for part in path.parts[:-1]]
        split_dirs.update("/".join(path.parts[:i + 1]) for i, part in enumerate(lineage) if part in SPLIT_NAMES)
        labels = set(lineage) & {"normal", "defect"}
        ext = path.suffix.lower()
        if len(labels) != 1 or ext not in IMAGE_EXTENSIONS | {".txt"}:
            issues["unclassified_files"].append(rel)
            continue
        label = labels.pop()
        role = "caption" if ext == ".txt" else "mask" if ext == ".png" and label == "defect" else "image"
        samples[(path.parent.as_posix(), path.stem.casefold(), label)][role].append(rel)
        totals[role] += 1

    for (_, stem, label), roles in sorted(samples.items()):
        images, masks, captions = (roles[k] for k in ("image", "mask", "caption"))
        for role, paths in roles.items():
            if len(paths) > 1:
                issues["ambiguous_pairings"].append({"role": role, "paths": paths})
        mask_sizes = {rel: decode(rel, "mask") for rel in masks}
        if not images:
            issues["orphan_annotations"].extend(masks + captions)
        for rel in images:
            totals[label] += 1
            groups[hashes[rel]].append(rel)
            size = decode(rel, "image")
            sample_id = re.fullmatch(r"t(\d+)-d(\d+)-\d+", stem)
            if sample_id:
                texture, defect = map(int, sample_id.groups())
                textures[f"T{texture}"] += 1
                if (defect == 0) != (label == "normal"):
                    issues["label_conflicts"].append(rel)
            else:
                issues["unparsed_ids"].append(rel)
            if label == "defect" and not masks:
                issues["missing_masks"].append(rel)
            for mask, mask_size in mask_sizes.items():
                if size and mask_size and size != mask_size:
                    issues["mask_dimension_mismatches"].append({"image": rel, "mask": mask, "sizes": [size, mask_size]})
            if not captions:
                issues["missing_captions"].append(rel)
            for caption in captions:
                try:
                    content = (root / caption).read_text(encoding="utf-8-sig").strip()
                except (OSError, UnicodeError):
                    content = ""
                caption_texture = re.search(r"\btexture (\d+)\b", content, re.I)
                kind = re.search(r"of type (.+?), characterized as", content, re.I)
                if not caption_texture or (label == "defect" and not kind) or (label == "normal" and "defect-free" not in content.casefold()):
                    issues["invalid_captions"].append(caption)
                if caption_texture and sample_id and int(caption_texture[1]) != texture:
                    issues["label_conflicts"].append(caption)
                if kind and sample_id and label == "defect":
                    defects[f"D{defect} {kind[1]}"] += 1
    duplicate_groups = {digest: paths for digest, paths in groups.items() if len(paths) > 1}
    for paths in duplicate_groups.values():
        if len({part.lower() for path in paths for part in Path(path).parts[:-1]} & SPLIT_NAMES) > 1:
            issues["possible_cross_split_duplicates"].append(paths)
        if any("normal" in Path(p).parts for p in paths) and any("defect" in Path(p).parts for p in paths):
            issues["cross_label_duplicates"].append(paths)
    return dict(totals=totals, formats=formats, resolutions=sizes, textures=textures, defect_categories=defects,
                mask_encodings=mask_encodings, split_directories=sorted(split_dirs),
                duplicate_groups=duplicate_groups, issue_counts={k: len(v) for k, v in issues.items()}, issues=issues)


def main():
    parser = argparse.ArgumentParser(description="Audit the documented LangFabric JPG/PNG/TXT layout.")
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--charter", type=Path, required=True)
    args = parser.parse_args()
    root, output, charter = (p.resolve() for p in (args.root, args.out, args.charter))
    if not root.is_dir() or output.is_relative_to(root) or charter.is_relative_to(output):
        parser.error("Use an existing dataset directory and a separate output directory outside protected inputs.")
    before_charter = sha256(charter.read_bytes()).hexdigest()
    before = inventory(root)
    if not before:
        parser.error("The dataset tree has no files.")
    report = audit(root, before)
    report.update(dataset_root=str(root), file_count=len(before), python=sys.version,
                  charter_sha256=before_charter, dataset_unchanged=before == inventory(root),
                  charter_unchanged=before_charter == sha256(charter.read_bytes()).hexdigest())
    output.mkdir(parents=True, exist_ok=True)
    (output / "file_sha256.json").write_text(json.dumps(before, indent=2) + "\n", encoding="utf-8")
    (output / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k not in {"issues", "duplicate_groups"}}, indent=2))
    print(f"Duplicate image groups: {len(report['duplicate_groups'])}")
    return 0 if report["dataset_unchanged"] and report["charter_unchanged"] and report["totals"].get("image") else 1


if __name__ == "__main__":
    raise SystemExit(main())

