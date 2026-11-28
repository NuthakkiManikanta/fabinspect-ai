"""The frozen Phase 13 protocol accepts development validation only."""
import csv
from collections import Counter, defaultdict
from hashlib import file_digest, sha256
from importlib.metadata import distributions
import json
from pathlib import Path
import platform
import sqlite3
import subprocess
from time import perf_counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import (accuracy_score, average_precision_score, classification_report, confusion_matrix,
                             precision_recall_curve, roc_auc_score, roc_curve)
import torch

from ai_engine.inference.defect_type import CHECKPOINT, CLASSES, PREPROCESS, Predictor
from ai_engine.inference.inspection import AVAILABLE_MODELS, decode_image
from ai_engine.inference.response import ANOMALY_SCORE, CLASSIFIER, normalize_prediction
from backend.complete_inspection import complete
from backend.config import PROJECT
from backend.services import Registry
from scripts.phase9_data import LABELS

OUT = PROJECT / "results/evidence"
GRAPHS = PROJECT / "results/graphs"


def write(name, value):
    (OUT / f"phase13-{name}.json").write_text(json.dumps(value, indent=2), encoding="utf-8")


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def manifest(split):
    with (PROJECT / f"dataset/manifests/{split}.csv").open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    assert all(row["partition"] == split for row in rows)
    return rows


def freeze(registry, classifier):
    summary = {}
    seen = {key: set() for key in ("sample_id", "sha256", "related_group")}
    for split, expected in (("train", 4491), ("validation", 955), ("test", 938)):
        rows = manifest(split)
        assert len(rows) == expected
        for key in seen:
            values = {row[key] for row in rows}
            assert not seen[key] & values
            seen[key].update(values)
        summary[split] = {"rows": len(rows), "labels": dict(Counter(r["binary_label"] for r in rows)),
                          "texture_counts": dict(Counter(r["texture"] for r in rows)),
                          "sha256": digest(PROJECT/f"dataset/manifests/{split}.csv")}
    assert summary["test"]["labels"] == {"normal":848,"defective":90}
    identity = json.loads((OUT/"phase12-integrity.json").read_text())
    model_state = {}
    for name in AVAILABLE_MODELS:
        _, version, state = registry.load(name)
        prior = identity["checkpoints"][name]
        assert version == prior["hash"] and state["decision_threshold"] == prior["saved_threshold_identical_bytes"]
        model_state[name] = {"sha256":version,"threshold":state["decision_threshold"],"preprocess":state["preprocessing"]}
    prior = identity["checkpoints"]["multiclass"]
    assert digest(CHECKPOINT)==prior["hash"] and classifier.threshold==prior["saved_threshold_identical_bytes"]
    model_state["multiclass"] = {"sha256":prior["hash"],"threshold":classifier.threshold,
                                  "preprocess":PREPROCESS,"classes":CLASSES}
    files = {}
    for directory in ("ai_engine","backend","frontend/src","configs"):
        for p in sorted((PROJECT/directory).rglob("*")):
            if p.is_file() and p.suffix in {".py",".tsx",".ts",".css",".json"}:
                files[p.relative_to(PROJECT).as_posix()] = digest(p)
    head = subprocess.run(["git","rev-parse","--verify","HEAD"],cwd=PROJECT,capture_output=True,text=True)
    write("configuration", {"protocol_sha256":digest(PROJECT/"documentation/PHASE_13_EVALUATION_PROTOCOL.md"),
          "charter_sha256":digest(PROJECT/"documentation/CAPSTONE_CHARTER.md"),"models":model_state,
          "head":head.stdout.strip() if head.returncode==0 else None,
          "working_source_sha256":sha256(json.dumps(files,sort_keys=True).encode()).hexdigest(),
          "parts":summary,"heldout_contents_opened":False,"python":platform.python_version(),"torch":torch.__version__,
          "sqlite":sqlite3.sqlite_version,"os":platform.platform(),"torch_threads":torch.get_num_threads(),
          "requirements_sha256":digest(PROJECT/"requirements.txt"),"npm_lock_sha256":digest(PROJECT/"frontend/package-lock.json"),
          "python_packages":{d.metadata["Name"]:d.version for d in distributions() if d.metadata["Name"]}})


def detection(rows):
    y = np.array([r["actual"]=="defective" for r in rows])
    d = np.array([r["decision"] for r in rows])
    valid = np.array([r["score"] is not None for r in rows])
    scores = np.array([r["score"] for r in rows if r["score"] is not None])
    tp = int(sum(y & (d=="REJECT")))
    fp = int(sum(~y & (d=="REJECT")))
    tn = int(sum(~y & (d=="PASS")))
    fn = int(sum(y & (d=="PASS")))
    holds = int(sum(d=="HOLD"))
    div = lambda x,z: x/z if z else None
    recall = div(tp,sum(y))
    specificity = div(tn,sum(~y))
    both = len(set(y[valid]))==2
    return {"n":len(rows),"tn":tn,"fp":fp,"tp":tp,"fn":fn,"hold":holds,"accuracy":div(tn+tp,len(rows)),
            "precision":div(tp,tp+fp),"recall":recall,"specificity":specificity,
            "f1":div(2*tp,tp+fp+sum(y)),
            "balanced_accuracy":(recall+specificity)/2 if recall is not None and specificity is not None else None,
            "score_coverage":div(sum(valid),len(rows)),"auroc":roc_auc_score(y[valid],scores) if both else None,
            "ap":average_precision_score(y[valid],scores) if both else None}


def interval(values):
    return np.percentile(values,[2.5,97.5]).tolist() if values else None


def ci(rows, other=None):
    groups=defaultdict(list)
    for index,row in enumerate(rows):
        groups[row["group"]].append(index)
    groups=list(groups.values())
    rng=np.random.default_rng(42)
    stats=defaultdict(list)
    for resample in rng.integers(len(groups),size=(1000,len(groups))):
        indexes=[i for key in resample for i in groups[key]]
        if other is not None:
            lhs=detection([rows[i] for i in indexes])["auroc"]
            rhs=detection([other[i] for i in indexes])["auroc"]
            if lhs is not None and rhs is not None:
                stats["paired_auroc_delta"].append(lhs-rhs)
        else:
            calculated=detection([rows[i] for i in indexes])
            for key in ("accuracy","precision","recall","specificity","f1","balanced_accuracy","auroc","ap"):
                if calculated[key] is not None:
                    stats[key].append(calculated[key])
    return {k:interval(v) for k,v in stats.items()}


def wilson(wins,total):
    if not total:
        return None
    p=wins/total
    z=1.959964
    center=(p+z*z/(2*total))/(1+z*z/total)
    width=z*((p*(1-p)/total+z*z/(4*total*total))**.5)/(1+z*z/total)
    return [max(0,center-width),min(1,center+width)]


def typing(rows):
    eligible=[r for r in rows if r["type_target"]]
    labels=list(CLASSES)
    targets=[r["type_target"] for r in eligible]
    predicted=[r.get("defect_type") or "Unknown" for r in eligible]
    accepted=[r for r in eligible if r.get("defect_type")]
    correct=int(sum(a==b for a,b in zip(targets,predicted)))
    report=classification_report(targets,predicted,labels=labels,output_dict=True,zero_division=0)
    for label in CLASSES:
        total=targets.count(label)
        good=sum(a==b==label for a,b in zip(targets,predicted))
        report[label]["recall_wilson95"]=wilson(good,total)
    return {"n":len(eligible),"supported_counts":dict(Counter(targets)),"correct":correct,
            "unknown":sum(r["classification_status"]=="UNKNOWN" for r in eligible),
            "accuracy":accuracy_score(targets,predicted),"accuracy_wilson95":wilson(correct,len(eligible)),
            "accepted":len(accepted),"coverage":len(accepted)/len(eligible),"coverage_wilson95":wilson(len(accepted),len(eligible)),
            "accepted_accuracy":correct/len(accepted) if accepted else None,
            "accepted_accuracy_wilson95":wilson(correct,len(accepted)),
            "report":report,"confusion":confusion_matrix(targets,predicted,labels=labels+["Unknown"]).tolist(),
            "unsupported_statuses":dict(Counter(r["classification_status"] for r in rows if not r["type_target"]))}


def plot(metrics, models, types):
    fig,axes=plt.subplots(2,2,figsize=(13,9))
    ax,bx,cx,dx=axes.ravel()
    for name, rows in models.items():
        y=[r["actual"]=="defective" for r in rows if r["score"] is not None]
        scores=[r["score"] for r in rows if r["score"] is not None]
        fpr,tpr,_=roc_curve(y,scores)
        precision,recall,_=precision_recall_curve(y,scores)
        ax.plot(fpr,tpr,label=name)
        bx.plot(recall,precision,label=name)
    ax.set(title="Development ROC",xlabel="False-positive rate",ylabel="True-positive rate")
    bx.set(title="Development precision–recall",xlabel="Recall",ylabel="Precision")
    ax.legend(fontsize=8)
    bx.legend(fontsize=8)
    names=list(models)
    vals=[metrics[k]["auroc"] for k in names]
    bounds=[metrics[k]["group_ci95"]["auroc"] for k in names]
    centers=[(low+high)/2 for low,high in bounds]
    cx.barh(names,vals)
    cx.errorbar(centers,names,xerr=[(high-low)/2 for low,high in bounds],fmt="none",ecolor="black")
    cx.set(title="AUROC and related-group bootstrap intervals",xlim=(0.65,1))
    dx.barh(CLASSES,[types["report"][k]["recall"] for k in CLASSES])
    dx.set(title="Standalone provisional recall",xlim=(0,1.05))
    fig.tight_layout()
    fig.savefig(GRAPHS/"phase13_development_comparison.png",dpi=150)
    plt.close(fig)
    labels=[*CLASSES,"Unknown"]
    matrix=np.array(types["confusion"])
    fig,ax=plt.subplots(figsize=(9,7))
    ax.imshow(matrix,cmap="Blues")
    for (y,x),v in np.ndenumerate(matrix):
        ax.text(x,y,str(v),ha="center",va="center")
    ax.set(xticks=range(len(labels)),yticks=range(len(labels)),xticklabels=labels,yticklabels=labels,
           xlabel="Predicted type",ylabel="Provisional label")
    ax.tick_params(axis="x",labelrotation=35)
    fig.tight_layout()
    fig.savefig(GRAPHS/"phase13_type_confusion.png",dpi=150)
    plt.close(fig)


def main():
    torch.set_num_threads(3)
    registry=Registry()
    classifier=Predictor()
    freeze(registry,classifier)
    rows=manifest("validation")
    models={key:[] for key in AVAILABLE_MODELS}
    typed=[]
    pipeline=[]
    for index,row in enumerate(rows,1):
        data=(PROJECT/row["image_path"]).read_bytes()
        pixels=decode_image(data)
        start=perf_counter()
        decision, preview, maps=complete(data,registry.load,lambda:classifier)
        elapsed=perf_counter()-start
        target=LABELS.get(row["defect_code"])
        target=target if target and target.casefold()==row["caption_defect_name"].casefold() else None
        base={"sample_id":row["sample_id"],"actual":row["binary_label"],"texture":row["texture"],
              "group":row["related_group"],"type_target":target,"caption_label":row["caption_defect_name"]}
        if maps:
            assert maps["heatmap"].size==maps["overlay"].size==preview.size
            assert maps["raw_map"].shape==preview.size[::-1]
        if decision["decision"]=="PASS":
            assert not maps and decision["classification_status"]=="NOT_APPLICABLE"
        if maps and not any(r["maps"] for r in pipeline):
            for name in ("heatmap","overlay"):
                maps[name].save(GRAPHS/f"phase13_{name}.png")
            preview.save(GRAPHS/"phase13_original.png")
        pipeline.append({**base,**decision,"elapsed_seconds":elapsed,"maps":sorted(maps)})
        for name in models:
            if name=="resnet18":
                output=decision
                verdict=decision["decision"]
            else:
                predictor=registry.load(name)[0]
                kind=ANOMALY_SCORE if name in ("patchcore","padim","enhanced_patchcore") else CLASSIFIER
                try:
                    output=normalize_prediction(predictor.predict(pixels,render=False),name,kind)
                    verdict="REJECT" if output["predicted_class"]=="defective" else "PASS"
                except Exception:
                    output={}
                    verdict="HOLD"
            models[name].append({**base,"score":output.get("score"),"decision":verdict,"seconds":output.get("inference_seconds")})
        if row["binary_label"]=="defective":
            result=classifier.predict_image(pixels)
            typed.append({**base,"defect_type":result["category"],"classification_status":result["status"],
                          "score":result["score"],"seconds":result["inference_seconds"]})
        if index%100==0:
            print(index,flush=True)
    write("predictions",{"binary":models,"standalone_type":typed,"complete":pipeline})
    report={}
    for name,predictions in models.items():
        report[name]={**detection(predictions),"group_ci95":ci(predictions),
                      "per_texture":{t:detection([r for r in predictions if r["texture"]==t])
                                     for t in sorted({r["texture"] for r in predictions})}}
    pair=ci(models["enhanced_patchcore"],models["patchcore"])
    types=typing(typed)
    run={"detection":detection(pipeline),"classification_on_all_supported_defects":typing(
          [row for row in pipeline if row["actual"]=="defective"]),
         "manual_review":sum(row["manual_review_required"] for row in pipeline),
         "unknown":sum(row["classification_status"]=="UNKNOWN" for row in pipeline),
         "rejected_unsupported_assigned":sum(bool(row.get("defect_type")) for row in pipeline if
                    row["actual"]=="defective" and not row["type_target"]),
         "maps":sum(bool(row["maps"]) for row in pipeline),
         "latency_ms":dict(zip(("p50","p95","p99"),np.percentile([r["elapsed_seconds"]*1000 for r in pipeline],[50,95,99]).tolist()))}
    write("evaluation",{"binary":report,"enhanced_minus_patchcore":pair,"standalone_type":types,"complete":run})
    plot(report,models,types)


if __name__=="__main__":
    main()

