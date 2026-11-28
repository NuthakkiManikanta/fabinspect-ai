"""Bounded, grouped exploratory research on the fixed development data."""
import csv
from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import re
from time import perf_counter

import numpy as np
from sklearn.linear_model import LogisticRegression
import torch

from ai_engine.data.preprocessing import Transform
from ai_engine.evaluation.baselines import bootstrap, texture_metrics, validation_rows, verify_frozen
from ai_engine.evaluation.binary import binary_score_metrics, select_threshold
from ai_engine.models.anomaly import SpatialBackbone, coreset
from ai_engine.models.enhanced import FeatureStream, embedding_parameters, enhanced_maps, fuse
from ai_engine.training.anomaly import check_reference, development_data
from ai_engine.training.supervised import (FabricDataset, atomic_json, loader,
                                           save_checkpoint, sha256)
from scripts.prepare_phase2 import assign

ROLES = {"train": "tuning", "validation": "calibration", "test": "evaluation"}


def split_development(rows, fractions, seed):
    copy = [dict(row) for row in rows]
    assign(copy, fractions, seed)
    groups = {}
    roles = {name: [] for name in ROLES.values()}
    for position, row in enumerate(copy):
        role = ROLES[row["partition"]]
        if groups.setdefault(row["related_group"], role) != role:
            raise ValueError("Development group crosses research partitions")
        roles[role].append(position)
    return roles


def reference_subset(rows, count, seed):
    check_reference(rows)
    if count is None or count >= len(rows):
        return rows
    if count < 2:
        raise ValueError("Need at least two normal fitting samples")
    by_texture = defaultdict(list)
    for row in rows:
        by_texture[row["texture"]].append(row)
    cohorts = [by_texture[key] for key in sorted(by_texture)]
    randomizer = random.Random(seed)
    for cohort in cohorts:
        randomizer.shuffle(cohort)
    return [cohort[i] for i in range(max(map(len, cohorts))) for cohort in cohorts if i < len(cohort)][:count]


def feature_key(config):
    return (tuple(config["layers"]), config["grid"], config["border"], tuple(config["texture"]),
            config["deep_dims"], config["bank_size"], config["texture_weight"])


@torch.inference_mode()
def fit_variants(backbone, batches, configs, run):
    start = perf_counter()
    candidates = {feature_key(config): defaultdict(list) for config in configs.values()}
    unique = {feature_key(config): config for config in configs.values()}
    sampling = torch.Generator().manual_seed(run["seed"])
    processed = 0
    component_time = {key: 0.0 for key in unique}
    for batch, (images, labels) in enumerate(batches, 1):
        if labels.ne(0).any():
            raise ValueError("Enhanced reference fitting requires normal images only")
        stream = FeatureStream(backbone(images), images)
        grids = {config["grid"] for config in unique.values()}
        positions = {size: torch.rand((len(images), size * size), generator=sampling).topk(
            run["candidates_per_image"]).indices for size in sorted(grids)}
        for key, config in unique.items():
            branch_started = perf_counter()
            picks = positions[config["grid"]]
            for name, features in stream.feature_groups(config).items():
                flat = features.flatten(1, 2)
                sample = flat.gather(1, picks.unsqueeze(-1).expand(-1, -1, flat.shape[-1]))
                candidates[key][name].append(sample.flatten(0, 1))
            component_time[key] += perf_counter() - branch_started
        processed += len(images)
        if batch == 1 or batch % 32 == 0:
            elapsed = perf_counter() - start
            print(f"Reference {batch}/{len(batches)}: {elapsed:.1f}s, projected {elapsed*len(batches)/batch:.1f}s",
                  flush=True)
    if processed != len(batches.dataset):
        raise ValueError("Incomplete reference fit")
    banks = {}
    build_times = {}
    for key, config in unique.items():
        mark = perf_counter()
        values = {name: torch.cat(parts) for name, parts in candidates[key].items()}
        parameters = embedding_parameters(values, config, torch.Generator().manual_seed(run["seed"]))
        embedded = fuse(values, parameters, config)
        parameters["bank"], parameters["coreset_indices"] = coreset(
            embedded, min(config["bank_size"], len(embedded)), run["projection_dim"], run["seed"])
        parameters["candidate_count"] = len(embedded)
        banks[key] = parameters
        build_times[key] = component_time[key] + perf_counter() - mark
    return ({name: banks[feature_key(config)] for name, config in configs.items()},
            {name: build_times[feature_key(config)] for name, config in configs.items()},
            perf_counter() - start)


@torch.inference_mode()
def score_variants(backbone, batches, fitted, configs):
    output = {name: [] for name in configs}
    for batch, (images, _) in enumerate(batches, 1):
        features = backbone(images)
        stream = FeatureStream(features, images)
        maps = {}
        for name, config in configs.items():
            key = feature_key(config)
            if key in maps:
                from ai_engine.models.enhanced import image_scores
                values = image_scores(maps[key], config)
            else:
                values, maps[key] = enhanced_maps(features, images, fitted[name], config, stream=stream)
            if not torch.isfinite(values).all():
                raise ValueError(f"Nonfinite score for {name}")
            output[name].extend(values.tolist())
        if batch == 1 or batch % 20 == 0:
            print(f"Scored development batch {batch}/{len(batches)}", flush=True)
    return {name: np.array(values, dtype=np.float64) for name, values in output.items()}


def read_tags(project, rows):
    tags = {}
    for row in rows:
        if row["binary_label"] == "normal":
            continue
        caption = (project / row["caption_path"]).read_text(encoding="utf-8-sig")
        extent = re.search(r"\b(tiny|small|medium|large) extent\b", caption, re.I)
        position = caption.lower().partition("following positions")[2]
        tags[row["sample_id"]] = {"extent": extent[1].lower() if extent else None,
                                  "edge_caption": bool(re.search(r"\b(edge|border|corner|left|right|top|bottom)\b",
                                                                 position)),
                                  "position_text": position.strip()}
    return tags


def probabilities(values, parameters):
    if parameters is None:
        return None
    scaled = (np.asarray(values) - parameters["mean"]) / parameters["scale"]
    logits = scaled * parameters["coefficient"] + parameters["intercept"]
    return 1 / (1 + np.exp(-np.clip(logits, -80, 80)))


def calibrate(scores, truth, indices, groups):
    labels = truth[indices]
    values = scores[indices]
    if len(set(groups[i] for i in indices)) < 12 or min(np.bincount(labels, minlength=2)) < 10:
        return None
    scale = float(values.std())
    if not scale:
        return None
    mean = float(values.mean())
    model = LogisticRegression(C=1.0).fit(((values - mean) / scale).reshape(-1, 1), labels)
    return {"mean": mean, "scale": scale, "coefficient": float(model.coef_[0, 0]),
            "intercept": float(model.intercept_[0]), "calibration_count": len(labels),
            "calibration_positives": int(labels.sum()), "method": "logistic_c1"}


def calibration_report(probability, truth, reference_prevalence):
    bins = np.minimum((probability * 10).astype(int), 9)
    observed = []
    for index in range(10):
        chosen = bins == index
        if chosen.any():
            observed.append({"bin": index, "count": int(chosen.sum()),
                             "mean_probability": float(probability[chosen].mean()),
                             "positive_fraction": float(truth[chosen].mean())})
    return {"brier": float(np.mean((probability - truth) ** 2)),
            "prevalence_only_brier": float(np.mean((reference_prevalence - truth) ** 2)),
            "ece": float(sum(row["count"] * abs(row["mean_probability"] - row["positive_fraction"])
                             for row in observed) / len(truth)), "bins": observed, "count": len(truth)}


def configuration_metrics(truth, scores, threshold, rows, tags):
    result = binary_score_metrics(truth, scores, threshold)
    flags = scores >= threshold
    for name, condition in (("tiny", lambda tag: tag.get("extent") == "tiny"),
                             ("edge_caption", lambda tag: tag.get("edge_caption"))):
        chosen = [i for i, row in enumerate(rows) if condition(tags.get(row["sample_id"], {}))]
        result[name] = {"count": len(chosen), "detected": int(flags[chosen].sum()),
                        "sample_ids": [rows[i]["sample_id"] for i in chosen]}
    return result


def construct_batches(project, rows, transform, run, partition):
    return loader(FabricDataset(project, rows, transform, partition=partition), run)


def run(project, config, smoke=False):
    torch.set_num_threads(config["threads"])
    torch.manual_seed(config["seed"])
    all_normal, validation, hashes = development_data(project, {"reference_limit": None}, False)
    choices = {name: {**config["defaults"], **overrides} for name, overrides in config["experiments"].items()}
    if smoke:
        choices = {name: {**choices[name], "bank_size": 16} for name in ("A1", "A5")}
    transform = Transform.from_config(project / "configs/phase2.json")
    prior = json.loads((project / "results/metrics/phase5/evaluation.json").read_text())
    truth, baseline_scores, frozen = verify_frozen(project, validation)
    if any(row["artifact_sha256"] != prior["models"][key]["artifact_sha256"] or
           row["threshold"] != prior["models"][key]["threshold"] for key, row in frozen.items()):
        raise ValueError("Phase 5 frozen reference changed")
    source = torch.load(project / "checkpoints/patchcore_baseline.pth", map_location="cpu", weights_only=True)
    backbone = SpatialBackbone(None)
    backbone.load_state_dict(source["backbone_weights"])
    roles = split_development(validation, config["split_fractions"], config["seed"])
    tuning = roles["tuning"]
    if smoke:
        tuning = [i for label in (0, 1) for i in [k for k in tuning if truth[k] == label][:8]]
    tune_rows = [validation[i] for i in tuning]
    tags = read_tags(project, validation)
    pilot_rows = reference_subset(all_normal, 16 if smoke else config["pilot_reference_count"], config["seed"])
    output = project / "results/metrics/phase6"
    if not smoke:
        output.mkdir(exist_ok=True)
        atomic_json(output / "development_design.json", {
            "configuration": config, "config_sha256": sha256(project / "configs/phase6.json"),
            "roles": {role: [validation[i]["sample_id"] for i in ids] for role, ids in roles.items()},
            "pilot_reference_ids": [row["sample_id"] for row in pilot_rows],
            "manifest_sha256": hashes,
        })
    fit, costs, pilot_wall = fit_variants(
        backbone, construct_batches(project, pilot_rows, transform, config, "train"), choices, config)
    tuning_scores = score_variants(backbone, construct_batches(project, tune_rows, transform, config, "validation"),
                                   fit, choices)
    if smoke:
        print("Phase 6 smoke fit and scoring succeeded.", flush=True)
        return

    selection_metrics = {"A0": configuration_metrics(truth[tuning], baseline_scores["patchcore"][tuning],
                         frozen["patchcore"]["threshold"], tune_rows, tags)}
    pilot_results = {"A0": {"metrics": selection_metrics["A0"], "threshold": frozen["patchcore"]["threshold"],
                            "reference_count": len(all_normal), "bank_shape": [2048, 384]}}
    score_vectors = {"A0": baseline_scores["patchcore"][tuning]}
    for name, scores in tuning_scores.items():
        threshold = select_threshold(truth[tuning], scores, preferred=None)
        metrics = configuration_metrics(truth[tuning], scores, threshold, tune_rows, tags)
        selection_metrics[name] = metrics
        pilot_results[name] = {"metrics": metrics, "threshold": threshold, "config": choices[name],
                               "reference_count": len(pilot_rows), "component_fit_seconds": costs[name],
                               "bank_shape": list(fit[name]["bank"].shape)}
        score_vectors[name] = scores
    base = selection_metrics["A0"]
    limits = config["selection"]
    eligible = [key for key in choices if
                selection_metrics[key]["recall"] >= base["recall"] + limits["minimum_tuning_recall_relative_to_frozen"]
                and selection_metrics[key]["tiny"]["detected"] >= base["tiny"]["detected"] -
                limits["maximum_tuning_tiny_misses_relative_to_frozen"]]

    def ranking(key):
        row = selection_metrics[key]
        return (-row["auroc"], -row["average_precision"], choices[key]["bank_size"], key)

    winner = min(eligible or list(choices), key=ranking)
    atomic_json(output / "ablation.json", {"pilot_reference": len(pilot_rows), "joint_pilot_seconds": pilot_wall,
                "selected": winner, "eligible": eligible, "fallback": not bool(eligible), "results": pilot_results})
    with (output / "pilot_tuning_scores.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["sample_id", "label", *score_vectors])
        writer.writerows((row["sample_id"], truth[tuning[i]], *(v[i] for v in score_vectors.values()))
                         for i, row in enumerate(tune_rows))
    print(f"Selected {winner}; refitting only that variant on {len(all_normal)} normal images", flush=True)
    chosen = {winner: choices[winner]}
    parameters, _, seconds = fit_variants(
        backbone, construct_batches(project, all_normal, transform, config, "train"), chosen, config)
    final = score_variants(backbone, construct_batches(project, validation, transform, config, "validation"),
                           parameters, chosen)[winner]
    threshold = select_threshold(truth[tuning], final[tuning], preferred=None)
    groups = [row["related_group"] for row in validation]
    calibration = calibrate(final, truth, roles["calibration"], groups)
    eval_ids = roles["evaluation"]
    eval_rows = [validation[i] for i in eval_ids]
    references = {**baseline_scores, "enhanced_patchcore": final}
    thresholds = {key: row["threshold"] for key, row in frozen.items()} | {"enhanced_patchcore": threshold}
    evaluation, diagnostic = {}, {}
    for key, vector in references.items():
        evaluation[key] = configuration_metrics(truth[eval_ids], vector[eval_ids], thresholds[key], eval_rows, tags)
        diagnostic[key] = configuration_metrics(truth, vector, thresholds[key], validation, tags)
    subsets = {key: vector[eval_ids] for key, vector in references.items()}
    flags = {key: vector >= thresholds[key] for key, vector in subsets.items()}
    confidence = bootstrap(truth[eval_ids], subsets, flags, [groups[i] for i in eval_ids], draws=1000)
    cal_metrics = None
    if calibration:
        cal_metrics = calibration_report(probabilities(final[eval_ids], calibration), truth[eval_ids],
                                         float(truth[roles["calibration"]].mean()))
    artifact = project / "checkpoints/enhanced_patchcore.pth"
    metadata = {
        "format_version": 1, "anomaly_model": "enhanced_patchcore",
        "backbone": source["backbone"], "backbone_sha256": source["backbone_sha256"],
        "backbone_weights": backbone.state_dict(), "preprocessing": vars(transform),
        "parameters": parameters[winner], "scoring_config": chosen[winner],
        "seed": config["seed"], "decision_threshold": threshold,
        "calibration": calibration, "reference_sample_count": len(all_normal),
        "reference_samples": [row["sample_id"] for row in all_normal], "manifest_sha256": hashes,
        "development_metrics": evaluation["enhanced_patchcore"], "selected_variant": winner,
        "display_range": [0., float(np.quantile(final[tuning], .99))],
    }
    save_checkpoint(artifact, metadata)
    atomic_json(output / "research.json", {
        "variant": winner, "configuration": chosen[winner], "thresholds": thresholds,
        "full_reference_count": len(all_normal), "fit_seconds": seconds,
        "artifact_sha256": sha256(artifact), "artifact_bytes": artifact.stat().st_size,
        "memory_bank_shape": list(parameters[winner]["bank"].shape),
        "pilot_reference_count": len(pilot_rows),
        "development_counts": {role: dict(Counter(validation[i]["binary_label"] for i in ids))
                               for role, ids in roles.items()},
        "evaluation": evaluation, "full_validation_diagnostic": diagnostic,
        "texture_evaluation": texture_metrics(eval_rows, truth[eval_ids], subsets, flags),
        "confidence": confidence, "calibration": calibration, "calibration_evaluation": cal_metrics,
        "heldout_image_contents_opened": False,
    })
    role_by_index = {index: role for role, ids in roles.items() for index in ids}
    with (output / "final_development_scores.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("sample_id", "image_path", "texture", "role", "label", "caption_extent",
                         "edge_caption", *references))
        for i, row in enumerate(validation):
            tag = tags.get(row["sample_id"], {})
            writer.writerow((row["sample_id"], row["image_path"], row["texture"], role_by_index[i],
                             truth[i], tag.get("extent"), tag.get("edge_caption", False),
                             *(vector[i] for vector in references.values())))
    print(winner, json.dumps(evaluation["enhanced_patchcore"]), flush=True)
