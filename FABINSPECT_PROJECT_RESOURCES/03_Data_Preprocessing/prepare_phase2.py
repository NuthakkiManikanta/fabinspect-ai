"""Build the fixed exploratory LangFabric development split and reports."""

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import random
import re
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.data.preprocessing import FIELDS, SPLITS, class_weights, load_rgb


def fingerprint(image):
    values = list(image.convert("L").resize((9, 8), Image.Resampling.LANCZOS).getdata())
    return sum((values[row * 9 + col] > values[row * 9 + col + 1]) << (row * 8 + col)
               for row in range(8) for col in range(8))


def groups(records, previews, overlap_tiles):
    """Join exact duplicates and high-confidence aligned visual candidates."""
    parent = {row["sample_id"]: row["sample_id"] for row in records}

    def root(sample):
        while parent[sample] != sample:
            parent[sample] = parent[parent[sample]]
            sample = parent[sample]
        return sample

    def join(first, second):
        left, right = sorted((root(first), root(second)))
        parent[right] = left

    exact = defaultdict(list)
    source_groups = defaultdict(list)
    for row in records:
        exact[row["sha256"]].append(row["sample_id"])
        if row.get("source_group"):
            source_groups[row["source_group"]].append(row["sample_id"])
    for members in (*exact.values(), *source_groups.values()):
        for member in members[1:]:
            join(members[0], member)

    tiles = defaultdict(set)
    for sample, signatures in overlap_tiles.items():
        for signature in signatures:
            tiles[signature].add(sample)
    shared_tiles = Counter()
    for members in tiles.values():
        ordered = sorted(members)
        for index, first in enumerate(ordered):
            for second in ordered[index + 1:]:
                shared_tiles[first, second] += 1
    overlap_links = []
    for (first, second), count in sorted(shared_tiles.items()):
        if count >= 2:
            join(first, second)
            overlap_links.append([first, second, count])

    bands = defaultdict(list)
    visual_links = []
    for sample, preview in previews.items():
        bits = fingerprint(preview)
        # Five disjoint bands guarantee a candidate for every distance <= 4.
        keys = [(offset, (bits >> offset) & ((1 << width) - 1))
                for offset, width in ((0, 13), (13, 13), (26, 13), (39, 13), (52, 12))]
        candidates = {pair for key in keys for pair in bands[key]}
        for old, old_bits in sorted(candidates):
            if (bits ^ old_bits).bit_count() > 4:
                continue
            delta = ImageChops.difference(preview, previews[old])
            mean_error = sum(ImageStat.Stat(delta).mean) / 3
            if mean_error <= 3:
                join(sample, old)
                visual_links.append([old, sample, round(mean_error, 4)])
        for key in keys:
            bands[key].append((sample, bits))

    for row in records:
        row["related_group"] = root(row["sample_id"])
    return {
        "exact_groups": [members for members in exact.values() if len(members) > 1],
        "visual_links": visual_links,
        "overlap_links": overlap_links,
    }


def assign(records, fractions, seed):
    if len(fractions) != len(SPLITS) or min(fractions) <= 0 or abs(sum(fractions) - 1) > 1e-9:
        raise ValueError("Expected three positive fractions summing to one")
    grouped = defaultdict(list)
    for row in sorted(records, key=lambda item: item["sample_id"]):
        grouped[row["related_group"]].append(row)

    def stratum(row):
        return row["binary_label"], row["texture"]

    targets = Counter(map(stratum, records))
    rng = random.Random(seed)
    units = list(grouped.values())
    rng.shuffle(units)
    units.sort(key=lambda unit: (-len(unit), min(targets[stratum(row)] for row in unit)))
    used = {split: Counter() for split in SPLITS}
    totals = Counter()
    for unit in units:
        strata = Counter(map(stratum, unit))

        def cost(choice):
            split, fraction = choice
            deviation = sum(
                (2 * (used[split][key] - fraction * targets[key]) + count)
                * count / max(1, targets[key])
                for key, count in strata.items()
            )
            return deviation, (totals[split] - fraction * len(records)) / fraction

        split, _ = min(zip(SPLITS, fractions, strict=True), key=cost)
        used[split].update(strata)
        totals[split] += len(unit)
        for row in unit:
            row["partition"] = split
    return used


def scan(project, inventory):
    stats = defaultdict(lambda: [0, 0.0, 0.0])
    rows, previews, tiles = [], {}, {}
    names_by_code = defaultdict(set)
    raw = project / "dataset/raw"
    for rel, checksum in sorted(inventory.items()):
        path = Path(rel)
        if path.suffix != ".jpg":
            continue
        sample = path.stem
        texture, code, _ = sample.split("-")
        label = {"normal": "normal", "defect": "defective"}[path.parent.name]
        caption = path.with_suffix(".txt")
        mask = path.with_suffix(".png").as_posix()
        if caption.as_posix() not in inventory or (label == "defective" and mask not in inventory):
            raise ValueError(f"Missing sidecar for {sample}")
        content = (raw / caption).read_text(encoding="utf-8-sig")
        match = re.search(r"of type (.+?), characterized as", content, re.I)
        if label == "defective" and not match:
            raise ValueError(f"Missing reported defect name for {sample}")
        name = match[1] if match else ""
        if name:
            names_by_code[code].add(name.casefold())

        image = load_rgb(raw / path)
        small = image.resize((64, 64), Image.Resampling.BOX)
        gray = small.convert("L")
        statistics = ImageStat.Stat(gray)
        values = stats[label]
        values[0] += 1
        values[1] += statistics.mean[0]
        values[2] += statistics.stddev[0]
        previews[sample] = small.resize((32, 32), Image.Resampling.BOX)
        # Compare informative 16x16 tiles at 8px offsets on the 64px luminance grid.
        signatures = set()
        for y in range(0, 49, 8):
            for x in range(0, 49, 8):
                patch = gray.crop((x, y, x + 16, y + 16))
                low, high = patch.getextrema()
                if high - low >= 24:
                    signatures.add(patch.tobytes())
        tiles[sample] = signatures
        prefix = Path("dataset/raw")
        rows.append(dict(sample_id=sample, image_path=(prefix / path).as_posix(),
                         binary_label=label, texture=texture, defect_code=code,
                         caption_defect_name=name,
                         mask_path=(prefix / mask).as_posix() if mask in inventory else "",
                         caption_path=(prefix / caption).as_posix(), width=image.width,
                         height=image.height, sha256=checksum, source_group="",
                         annotation_status="verified_binary" if label == "normal"
                         else "verified_binary;reported_name_only;mask_encoding_unresolved"))
    for row in rows:
        if len(names_by_code[row["defect_code"]]) > 1:
            row["annotation_status"] += ";conflicting_defect_code"
    return rows, previews, tiles, {
        label: {"count": count, "mean_luminance": mean / count,
                "mean_within_image_luminance_sd": spread / count}
        for label, (count, mean, spread) in stats.items()
    }


def write_manifest(path, rows):
    if path.is_file():
        with path.open("r", encoding="utf-8", newline="") as stream:
            reader = csv.DictReader(stream)
            existing = list(reader)
        expected = [{key: str(row[key]) for key in FIELDS} for row in rows]
        if reader.fieldnames != list(FIELDS) or existing != expected:
            raise ValueError(f"Refusing to change fixed manifest: {path}")
        return
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def bar_chart(path, title, entries):
    """Render grouped count bars with labelled values and a shared linear scale."""
    lab = 250
    span = 630
    row_height = 40
    image = Image.new("RGB", (970, 130 + row_height * len(entries)), "white")
    draw = ImageDraw.Draw(image)
    title_font = ImageFont.load_default(size=23)
    font = ImageFont.load_default(size=15)
    draw.text((24, 20), title, fill="#15283a", font=title_font)
    draw.text((24, 60), "Image count", fill="#374c5c", font=font)
    colors = ("#245f97", "#b54e28")
    grouped = len(entries[0][1]) == 2
    if grouped:
        for i, text in enumerate(("Normal", "Defective")):
            x = lab + i * 130
            draw.rectangle((x, 62, x + 13, 75), fill=colors[i])
            draw.text((x + 20, 61), text, fill="#15283a", font=font)
    maximum = max(value for _, values in entries for value in values)
    for index, (label, values) in enumerate(entries):
        y = 95 + index * row_height
        draw.text((24, y + 5), label, fill="#15283a", font=font)
        for i, value in enumerate(values):
            top = y + 17 * i
            end = lab + round(span * value / maximum)
            if value:
                draw.rectangle((lab, top, end, top + 12), fill=colors[i])
            draw.text((end + 6, top - 2), str(value), fill="#15283a", font=font)
    image.save(path)


def examples(project, output, rows):
    train = [row for row in rows if row["partition"] == "train"]
    normal = next(row for row in train if row["binary_label"] == "normal")
    defects = []
    textures = set()
    for row in train:
        if row["binary_label"] == "defective" and row["texture"] not in textures:
            defects.append(row)
            textures.add(row["texture"])
            if len(defects) == 3:
                break
    canvas = Image.new("RGB", (720, 72 + 221 * (1 + len(defects))), "white")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=16)
    draw.text((20, 20), "Training examples and unthresholded original masks", fill="#15283a", font=font)
    draw.text((20, 46), "Fabric image", fill="#374c5c", font=font)
    draw.text((238, 46), "Original mask (display scaled)", fill="#374c5c", font=font)
    for index, row in enumerate([normal, *defects]):
        y = 65 + 221 * index
        draw.text((20, y), f'{row["sample_id"]}  {row["binary_label"]}', fill="#15283a", font=font)
        for column, field in enumerate(("image_path", "mask_path")):
            if row[field]:
                data = load_rgb(project / row[field]).resize((180, 180), Image.Resampling.NEAREST)
                canvas.paste(data, (20 + 218 * column, y + 24))
    canvas.save(output)


def defect_texture_chart(path, cross, names):
    cell = 48
    left, top = 218, 90
    width = left + cell * len(cross) + 26
    canvas = Image.new("RGB", (width, top + 32 * len(names) + 25), "white")
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.load_default(size=15)
    title_font = ImageFont.load_default(size=22)
    draw.text((20, 16), "Caption-reported defects by fabric texture", fill="#15283a", font=title_font)
    draw.text((20, 49), "Cell values show image counts", fill="#374c5c", font=font)
    maximum = max(value for counts in cross.values() for value in counts.values())
    for column, (texture, counts) in enumerate(cross.items()):
        x = left + column * cell
        draw.text((x + 22, top - 12), texture, font=font, fill="#15283a", anchor="ms")
        for index, name in enumerate(names):
            y = top + index * 32
            if column == 0:
                draw.text((20, y + 14), name, font=font, fill="#15283a", anchor="lm")
            count = counts.get(name, 0)
            level = round(190 * count / maximum)
            draw.rectangle((x, y, x + cell - 3, y + 29),
                           fill=(238 - level, 245 - (level * 3 // 4), 252 - level // 3))
            draw.text((x + 22, y + 14), str(count), font=font,
                      fill="white" if level > 120 else "#15283a", anchor="mm")
    canvas.save(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    project = parser.parse_args().project.resolve()
    config = json.loads((project / "configs/phase2.json").read_text())
    inventory = json.loads((project / "results/dataset_verification/file_sha256.json").read_text())
    rows, previews, tiles, intensity = scan(project, inventory)
    if len({row["sample_id"] for row in rows}) != len(rows):
        raise ValueError("Dataset sample IDs must be unique")
    related = groups(rows, previews, tiles)
    used = assign(rows, config["split_fractions"], config["seed"])
    manifests, graphs, metrics = (project / path for path in
                                  ("dataset/manifests", "results/graphs", "results/metrics"))
    for directory in (manifests, graphs, metrics):
        directory.mkdir(parents=True, exist_ok=True)
    write_manifest(manifests / "langfabric.csv", rows)
    texture_ids = sorted({row["texture"] for row in rows}, key=lambda value: int(value[1:]))
    class_names = ("normal", "defective")
    matrix = Counter((row["binary_label"], row["texture"]) for row in rows)
    cross = {texture: Counter(row["caption_defect_name"] for row in rows
                             if row["texture"] == texture and row["caption_defect_name"])
             for texture in texture_ids}
    reported_names = Counter(row["caption_defect_name"] for row in rows if row["caption_defect_name"])
    normal_train = []
    partition_stats = {}
    memberships = defaultdict(set)
    for split in SPLITS:
        subset = [row for row in rows if row["partition"] == split]
        write_manifest(manifests / f"{split}.csv", subset)
        for row in subset:
            memberships[row["related_group"]].add(split)
        counts = Counter(row["binary_label"] for row in subset)
        partition_stats[split] = {
            "total": len(subset),
            "labels": {label: counts[label] for label in class_names},
            "textures": {texture: {label: used[split][label, texture] for label in class_names}
                         for texture in texture_ids},
        }
        if split == "train":
            weights = class_weights(subset)
            normal_train = [row for row in subset if row["binary_label"] == "normal"]
    if any(len(splits) != 1 for splits in memberships.values()):
        raise ValueError("Related group leaks across partitions")
    write_manifest(manifests / "anomaly_train.csv", normal_train)

    totals = Counter(row["binary_label"] for row in rows)
    summary = dict(samples=len(rows), labels=totals, defective_fraction=totals["defective"] / len(rows),
                   reported_defect_names=reported_names, defects_by_texture=cross,
                   image_sizes=dict(Counter(f'{row["width"]}x{row["height"]}' for row in rows)),
                   luminance_64x64=intensity, partitions=partition_stats,
                   class_weights=dict(zip(class_names, weights, strict=True)),
                   development_only=True, independent_acceptance=False, seed=config["seed"],
                   leakage=dict(overlapping_sample_ids=0, crossing_related_groups=0,
                                source_groups_known=len({row["source_group"] for row in rows
                                                         if row["source_group"]}),
                                groups=len(memberships),
                                group_size_histogram=Counter(Counter(row["related_group"] for row in rows).values()),
                                **{key: len(value) for key, value in related.items()}))
    for name, obj in (("phase2_summary", summary), ("phase2_related_pairs", related)):
        (metrics / f"{name}.json").write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    bar_chart(graphs / "binary_distribution.png", "Binary class distribution",
              [("LangFabric", tuple(totals[label] for label in class_names))])
    bar_chart(graphs / "textures.png", "Normal and defective images by texture",
              [(texture, tuple(matrix[label, texture] for label in class_names)) for texture in texture_ids])
    bar_chart(graphs / "reported_defects.png", "Caption-reported defect names",
              [(name, (count,)) for name, count in reported_names.most_common()])
    defect_texture_chart(graphs / "defects_by_texture.png", cross,
                         [name for name, _ in reported_names.most_common()])
    examples(project, graphs / "training_examples.png", rows)
    print(json.dumps({split: stats["labels"] for split, stats in partition_stats.items()}, indent=2))
    print(json.dumps(summary["leakage"], indent=2))


if __name__ == "__main__":
    main()
