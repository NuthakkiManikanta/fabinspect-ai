"""Copy validation demonstrations and record actual inference, including errors."""
import csv
import json
from shutil import copy2

from ai_engine.inference.defect_type import CLASSES, Predictor
from scripts.phase9_data import EVIDENCE, ROOT, candidates


def main():
    import torch
    torch.set_num_threads(4)
    classifier = Predictor()
    report = json.loads((EVIDENCE / "phase9-training.json").read_text(encoding="utf-8"))
    predictions = {row["sample_id"]: row for row in report["predictions"]}
    validation = candidates("validation")
    with (ROOT / "dataset/manifests/validation.csv").open(newline="", encoding="utf-8-sig") as stream:
        normal = {row["texture"]: row for row in csv.DictReader(stream) if row["binary_label"] == "normal"}
    selected = []
    for label in CLASSES:
        rows = [row for row in validation if row["target"] == label]
        misses = [row for row in rows if predictions[row["sample_id"]]["top_candidate"] != label]
        selected.extend(dict.fromkeys([rows[0]["sample_id"], (misses[0] if misses else min(rows, key=lambda row: predictions[row["sample_id"]]["score"]))["sample_id"]]))
    records = []
    for row in [*normal.values(), *(r for r in validation if r["sample_id"] in selected)]:
        target = row.get("target", "Normal")
        folder = ROOT / "DEMO_IMAGES" / ("NORMAL" if target == "Normal" else "DEFECTIVE")
        if target != "Normal":
            folder /= target.replace(" ", "_")
        folder.mkdir(parents=True, exist_ok=True)
        source = ROOT / row["image_path"]
        destination = folder / source.name
        if destination.exists() and destination.read_bytes() != source.read_bytes():
            raise ValueError(f"Refusing to replace {destination}")
        if not destination.exists():
            copy2(source, destination)
        result = classifier.predict(source.read_bytes())
        records.append({"image": destination.relative_to(ROOT).as_posix(), "texture": row["texture"],
                        "provisional_label": target, "prediction": result["category"],
                        "top_candidate": max(result["scores"], key=result["scores"].get), "score": result["score"],
                        "status": result["status"], "annotation_source": row["caption_path"]})
    with (ROOT / "DEMO_IMAGES/predictions.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    matched = {r["texture"] for r in validation}
    baseline = [r for r in records if r["provisional_label"] == "Normal" and r["texture"] in matched]
    (EVIDENCE / "phase9-normal-diagnostic.json").write_text(json.dumps({
        "matched_textures": len(baseline), "forced_classified": sum(r["status"] == "CLASSIFIED" for r in baseline),
        "interpretation": "Diagnostic only. The model has no normal output and these are not detection results.",
        "rows": baseline}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

