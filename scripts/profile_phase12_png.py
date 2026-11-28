"""Measure lossless PNG encoding choices on 30 frozen development images."""
import csv
from io import BytesIO
import json
from statistics import median
from time import perf_counter

from PIL import Image
import numpy as np

from backend.config import PROJECT


def main():
    with (PROJECT/"dataset/manifests/validation.csv").open(newline="",encoding="utf-8-sig") as stream:
        manifest=list(csv.DictReader(stream))
    rows=[r for r in manifest if r["binary_label"]=="normal"][:15]+[r for r in manifest if r["binary_label"]=="defective"][:15]
    records=[]
    for row in rows:
        assert row["partition"]=="validation"
        with Image.open(PROJECT/row["image_path"]) as source:
            original=source.convert("RGB")
        entry={"sample_id":row["sample_id"]}
        for level in (6,1):
            output=BytesIO()
            start=perf_counter()
            original.save(output,format="PNG",compress_level=level)
            entry[str(level)]={"ms":(perf_counter()-start)*1000,"bytes":output.tell()}
            with Image.open(output) as readback:
                assert readback.mode==original.mode and readback.size==original.size
                assert readback.tobytes()==original.tobytes()
        records.append(entry)
    summary={str(level):{"observations":len(records),"median_ms":median(x[str(level)]["ms"] for x in records),
                         "p95_ms":float(np.percentile([x[str(level)]["ms"] for x in records],95)),
                         "median_bytes":median(x[str(level)]["bytes"] for x in records)} for level in (6,1)}
    (PROJECT/"results/evidence/phase12-png-encoding.json").write_text(json.dumps(
        {"summary":summary,"all_pixels_equal":True,"records":records},indent=2),encoding="utf-8")
    print(summary,flush=True)


if __name__=="__main__":
    main()
