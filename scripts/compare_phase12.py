"""Generate matched Phase 12 comparison and numerical-equivalence evidence."""
from datetime import datetime
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"results/evidence"


def read(name):
    return json.loads((OUT/f"phase12-{name}.json").read_text())


def main():
    before,after=(read(stage+"-inference") for stage in ("before","after"))
    prod_before,prod_after=(read(stage+"-production") for stage in ("before","after"))
    compared=0
    total_score_diff=0.
    for stage in (None,"30","100"):
        a,b=(before["samples"],after["samples"]) if stage is None else (prod_before[stage]["items"],prod_after[stage]["items"])
        assert len(a)==len(b)
        for first,second in zip(a,b,strict=True):
            fields=("sample" if stage is None else "filename","decision","defect_type","classification_status")
            assert all(first.get(key)==second.get(key) for key in fields), (stage,first.get(fields[0]))
            difference=abs(first["score"]-second["score"])
            assert difference<1e-6
            total_score_diff=max(total_score_diff,difference)
            compared+=1
    rng=np.random.default_rng(42)
    deltas={}
    for field in ("asgi","warm"):
        values=np.array([(b[field]-a[field])*1000 for a,b in zip(before["samples"],after["samples"])])
        boots=np.median(values[rng.integers(len(values),size=(3000,len(values)))],axis=1)
        deltas[field]={"median_paired_delta_ms":float(np.median(values)),
                       "paired_bootstrap_95_interval_ms":np.percentile(boots,[2.5,97.5]).tolist()}
    output={"equivalence":{"matched_observations":compared,"max_abs_binary_score_difference":total_score_diff},
            "inference":{"before":before["summary"],"after":after["summary"]},"paired_deltas":deltas,"production":{}}
    for size in ("30","100"):
        output["production"][size]={}
        for key,record in (("before",prod_before[size]),("after",prod_after[size])):
            start=datetime.fromisoformat(record["started"])
            waits=[(datetime.fromisoformat(row["timestamp"])-start).total_seconds() for row in record["items"]]
            output["production"][size][key]={k:record[k] for k in
                ("actual_ipm","rate","elapsed_seconds","mean_seconds","median_seconds","p95_seconds","processed","counts","resources")}
            output["production"][size][key]["first_item_queue_wait_seconds"]=waits[0]
            output["production"][size][key]["median_elapsed_to_item_start_seconds"]=float(np.median(waits))
    (OUT/"phase12-comparison.json").write_text(json.dumps(output,indent=2),encoding="utf-8")
    fig,(ax,bx)=plt.subplots(1,2,figsize=(11,4))
    x=np.arange(2)
    for offset,label,data in ((-.17,"Phase 11 implementation",before),(.17,"Phase 12 implementation",after)):
        ax.bar(x+offset,[data["summary"][k]["median_ms"] for k in ("warm","asgi")],.34,label=label)
    for offset,label,data in ((-.17,"Before",prod_before),(.17,"After",prod_after)):
        bx.bar(x+offset,[data[k]["actual_ipm"] for k in ("30","100")],.34,label=label)
    ax.set(xticks=x,xticklabels=["Warm orchestration","End-to-end ASGI"],ylabel="Median latency (ms)")
    bx.set(xticks=x,xticklabels=["30-image queue","100-image queue"],ylabel="Actual inspections/min")
    ax.legend()
    bx.legend()
    fig.tight_layout()
    fig.savefig(ROOT/"results/graphs/phase12_performance.png",dpi=160)
    print(json.dumps(output["equivalence"]))


if __name__=="__main__":
    main()
