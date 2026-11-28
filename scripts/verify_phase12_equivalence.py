"""Verify the current complete pipeline against all archived validation decisions."""
from collections import Counter
import csv
import json
from pathlib import Path

import torch

from ai_engine.inference.defect_type import Predictor
from backend.complete_inspection import complete
from backend.services import Registry

ROOT=Path(__file__).resolve().parents[1]


def main():
    torch.set_num_threads(4)
    prior=json.loads((ROOT/"results/evidence/phase10-evaluation.json").read_text())
    original={r["sample_id"]:r for r in prior["predictions"]}
    counts=Counter()
    differences=[]
    score_delta=0.
    type_delta=0.
    registry=Registry()
    classifier=Predictor()
    with (ROOT/"dataset/manifests/validation.csv").open(newline="",encoding="utf-8-sig") as stream:
        for index,row in enumerate(csv.DictReader(stream),1):
            assert row["partition"]=="validation"
            expected=original[row["sample_id"]]
            result,_,assets=complete((ROOT/row["image_path"]).read_bytes(),registry.load,lambda:classifier)
            counts[(row["binary_label"],result["decision"])]+=1
            changes=[key for key in ("decision","defect_type","classification_status","localisation_status",
                                     "manual_review_required") if result.get(key)!=expected.get(key)]
            if changes:
                differences.append({"sample":row["sample_id"],"fields":changes})
            score_delta=max(score_delta,abs(result["score"]-expected["score"]))
            if result.get("classification_score") is not None:
                type_delta=max(type_delta,abs(result["classification_score"]-expected["classification_score"]))
            assert sorted(assets)==expected["map_assets"]
            if index%200==0:
                print(index,flush=True)
    result={"count":sum(counts.values()),"decision_counts":{"/".join(key):value for key,value in counts.items()},
            "differences":differences,"max_binary_score_delta":score_delta,"max_type_score_delta":type_delta,
            "frozen_evaluation":"phase10-evaluation.json"}
    (ROOT/"results/evidence/phase12-full-equivalence.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    assert result["count"]==955 and not differences and score_delta<1e-5 and type_delta<1e-5
    print(result)


if __name__=="__main__":
    main()
