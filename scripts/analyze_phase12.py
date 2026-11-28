"""Retrospective error and threshold diagnostics from frozen development outputs."""
import csv
from collections import Counter
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw
from sklearn.metrics import roc_curve, precision_recall_curve, roc_auc_score, average_precision_score
from sklearn.model_selection import StratifiedGroupKFold

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/"results/evidence"
GRAPHS=ROOT/"results/graphs"


def measures(y, decision):
    tp=int((y&decision).sum())
    fp=int((~y&decision).sum())
    fn=int((y&~decision).sum())
    tn=int((~y&~decision).sum())
    return {"tn":tn,"fp":fp,"tp":tp,"fn":fn,"accuracy":(tp+tn)/len(y),
            "precision":tp/max(tp+fp,1),"recall":tp/max(tp+fn,1),"f1":2*tp/max(2*tp+fp+fn,1)}


def gallery(rows, source, name):
    columns=8
    height=121
    image=Image.new("RGB",(columns*122,((len(rows)+columns-1)//columns)*height),"#edf3fb")
    draw=ImageDraw.Draw(image)
    for index,row in enumerate(rows):
        x,y=index%columns*122,index//columns*height
        with Image.open(ROOT/source[row["sample_id"]]["image_path"]) as picture:
            picture.thumbnail((112,92))
            image.paste(picture,(x+5,y+2))
        draw.text((x+4,y+96),row["sample_id"],fill="#102334")
        draw.text((x+4,y+107),f'score {row["score"]:.4f}',fill="#102334")
    image.save(GRAPHS/f"phase12_{name}.png")


def main():
    data=json.loads((EVIDENCE/"phase10-evaluation.json").read_text())["predictions"]
    with (ROOT/"dataset/manifests/validation.csv").open(newline="",encoding="utf-8-sig") as stream:
        manifest={r["sample_id"]:r for r in csv.DictReader(stream)}
    assert len(data)==len(manifest)==955 and all(r["partition"]=="validation" for r in manifest.values())
    y=np.array([r["binary_label"]=="defective" for r in data])
    score=np.array([r["score"] for r in data])
    threshold=data[0]["threshold"]
    seen=np.array([manifest[r["sample_id"]]["related_group"] for r in data])
    texture=np.array([manifest[r["sample_id"]]["texture"] for r in data])
    frozen=score>=threshold
    assert all(reject==(r["decision"]=="REJECT") for reject,r in zip(frozen,data))
    fp=[r for r,flag in zip(data,~y&frozen) if flag]
    fn=[r for r,flag in zip(data,y&~frozen) if flag]
    gallery(fp,manifest,"false_positives")
    gallery(fn,manifest,"false_negatives")
    def error_record(r):
        row=manifest[r["sample_id"]]
        return {"sample":r["sample_id"],"texture":row["texture"],"score":r["score"],"caption":r["observed_caption"],
                "local_code":row["defect_code"],"width":row["width"],"height":row["height"],
                "reported_type":r.get("defect_type"),"type_status":r.get("classification_status")}
    for label,result in (("false-positives",fp),("false-negatives",fn)):
        records=[error_record(row) for row in result]
        with (EVIDENCE/f"phase12-{label}.csv").open("w",newline="",encoding="utf-8") as stream:
            writer=csv.DictWriter(stream,fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
    tune, probe=next(StratifiedGroupKFold(n_splits=3,shuffle=True,random_state=42).split(score,y,seen))
    assert not set(seen[tune])&set(seen[probe])
    alternatives=[(measures(y[tune],score[tune]>=value),float(value)) for value in np.unique(score[tune])]
    best, option=max(((m,t) for m,t in alternatives if m["recall"]>=.95),key=lambda item:(item[0]["precision"],item[0]["recall"]))
    baseline=measures(y[probe],frozen[probe])
    evaluated=measures(y[probe],score[probe]>=option)
    experimental={"version":"phase12-threshold-probe-v1","operational":False,"threshold":option,
                  "method":"One seeded stratified related-group fold reserved for development probing; maximise precision at tuning recall >= .95.",
                  "tuning":best,"reserved_development_comparison":{"frozen":baseline,"experimental":evaluated},
                  "tuning_count":len(tune),"probe_count":len(probe)}
    (EVIDENCE/"phase12-experimental-threshold.json").write_text(json.dumps(experimental,indent=2),encoding="utf-8")
    buckets={
      "supported_defect": [r for r in data if r["supported_type"] and r["decision"]=="REJECT"],
      "unsupported_defect": [r for r in data if not r["supported_type"] and r["binary_label"]=="defective" and r["decision"]=="REJECT"],
      "normal_false_reject":fp,
    }
    types={}
    for name, rows in buckets.items():
        values=[r["classification_score"] for r in rows if r.get("classification_score") is not None]
        types[name]={"count":len(rows),"statuses":dict(Counter(r.get("classification_status") for r in rows)),
                     "scores":values,"median_score":float(np.median(values)) if values else None}
    score_cutoffs=(.9719939231872559,.99,.995,.999)
    abstention={str(cutoff):{name:sum(score>=cutoff for score in details["scores"])
                            for name,details in types.items()} for cutoff in score_cutoffs}
    per_texture={t:measures(y[texture==t],frozen[texture==t]) for t in sorted(set(texture))}
    result={"frozen":measures(y,frozen),"threshold":threshold,"auroc":roc_auc_score(y,score),
            "average_precision":average_precision_score(y,score),"per_texture":per_texture,"typing":types,
            "abstention_sensitivity":{"version":"phase12-retrospective-abstention-v1","operational":False,"accepted":abstention},
            "false_positive_texture":dict(Counter(manifest[r["sample_id"]]["texture"] for r in fp)),
            "false_negative":list(map(error_record,fn)),
            "experimental":experimental,"paired_pipeline_metrics_source":"phase10-evaluation.json"}
    (EVIDENCE/"phase12-validation-analysis.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    fig,axes=plt.subplots(2,3,figsize=(15,8))
    a,b,c,d,e,f=axes.ravel()
    a.hist(score[~y],bins=30,alpha=.65,label="Normal")
    a.hist(score[y],bins=30,alpha=.65,label="Defective")
    a.axvline(threshold,color="black",linestyle=":")
    a.set(title="Binary score distribution",xlabel="Uncalibrated score")
    a.legend()
    x,z,_=roc_curve(y,score)
    b.plot(x,z)
    b.set(title="ROC curve",xlabel="False positive rate",ylabel="True positive rate")
    p,r,_=precision_recall_curve(y,score)
    c.plot(r,p)
    c.set(title="Precision–recall curve",xlabel="Recall",ylabel="Precision")
    grid=np.linspace(0,1,101)
    for metric in ("precision","recall","f1"):
        d.plot(grid,[measures(y,score>=t)[metric] for t in grid],label=metric)
    d.axvline(threshold,color="black",linestyle=":")
    d.legend()
    d.set(title="Development threshold sensitivity",xlabel="Threshold")
    e.bar(list(per_texture),[v["fp"] for v in per_texture.values()])
    e.tick_params(axis="x",labelrotation=55)
    e.set(title="False rejections by texture")
    f.boxplot([v["scores"] for v in types.values()],tick_labels=["Supported","Unsupported","False reject"])
    f.axhline(.971993923,linestyle=":",color="black")
    f.set(title="Uncalibrated type scores")
    fig.tight_layout()
    fig.savefig(GRAPHS/"phase12_validation_diagnostics.png",dpi=150)


if __name__=="__main__":
    main()

