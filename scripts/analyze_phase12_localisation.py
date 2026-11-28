"""Compare exploratory localisation maps on a fixed validation-only sample."""
import csv
import json
from pathlib import Path
import torch
import numpy as np

from ai_engine.inference.inspection import decode_image
from backend.services import Registry

ROOT=Path(__file__).resolve().parents[1]


def main():
    torch.set_num_threads(3)
    predictions=json.loads((ROOT/"results/evidence/phase10-evaluation.json").read_text())["predictions"]
    with (ROOT/"dataset/manifests/validation.csv").open(newline="",encoding="utf-8-sig") as stream:
        rows={r["sample_id"]:r for r in csv.DictReader(stream)}
    assert len(rows)==955 and all(r["partition"]=="validation" for r in rows.values())
    # Include rejected normal images and the three defects missed by binary detection.
    selected=[p for p in predictions if p["binary_label"]=="normal" and p["decision"]=="REJECT"][:27]
    selected += [p for p in predictions if p["binary_label"]=="defective" and p["decision"]=="PASS"]
    registry=Registry()
    measures=[]
    for prediction in selected:
        row=rows[prediction["sample_id"]]
        image=decode_image((ROOT/row["image_path"]).read_bytes())
        for model in ("patchcore","enhanced_patchcore"):
            output=registry.load(model)[0].predict(image,render=True)
            raw=output["raw_spatial_map"]
            assert raw.shape==image.size[::-1]
            assert output["heatmap"].size==output["overlay"].size==image.size
            assert np.isfinite(raw).all()
            y,x=np.unravel_index(np.argmax(raw),raw.shape)
            border=(min(x,image.width-1-x)<.1*image.width or min(y,image.height-1-y)<.1*image.height)
            measures.append({"sample_id":row["sample_id"],"texture":row["texture"],"binary_label":row["binary_label"],
                             "model":model,"peak_in_outer_ten_percent":bool(border),"peak":[int(x),int(y)],
                             "dimensions":image.size,"seconds":output["inference_seconds"]})
    summary={}
    for model in ("patchcore","enhanced_patchcore"):
        matched=[row for row in measures if row["model"]==model and row["binary_label"]=="normal"]
        summary[model]={"false_rejects":len(matched),"border_peaks":sum(r["peak_in_outer_ten_percent"] for r in matched),
                        "original_resolution_verified":len(selected)}
    (ROOT/"results/evidence/phase12-localisation.json").write_text(json.dumps({
        "rule":"Raw spatial maximum in outer 10 percent of width or height; not mask validation.",
        "summary":summary,"observations":measures},indent=2),encoding="utf-8")
    print(summary)


if __name__=="__main__":
    main()
