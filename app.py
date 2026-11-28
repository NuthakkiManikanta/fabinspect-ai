"""FabInspect AI local Streamlit vertical slice."""
import json
from pathlib import Path
from time import perf_counter

import pandas as pd
import streamlit as st
import torch

from ai_engine.inference.anomaly import open_predictor
from ai_engine.inference import inspection
from ai_engine.inference.inspection import (ANOMALY, csv_export, image_png, inspect_batch,
                                            inspect_fabric, validation_samples)

PROJECT = Path(__file__).resolve().parent
GRAPHS = PROJECT / "results/graphs"
MODELS = getattr(inspection, "AVAILABLE_MODELS", inspection.MODELS)
ENHANCED = getattr(inspection, "ENHANCED", None)
TITLES = ("Dashboard", "Fabric inspection", "Defect localisation", "Model comparison",
          "Batch inspection", "Dataset and research")


@st.cache_resource(show_spinner=False)
def load_model(path, fingerprint):
    torch.set_num_threads(6)
    return open_predictor(path)


def get_model(name):
    path = PROJECT / "checkpoints" / MODELS[name][1]
    stat = path.stat()
    return load_model(path, (stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))


@st.cache_data(show_spinner=False)
def get_samples():
    return validation_samples(PROJECT)


def read_json(relative):
    return json.loads((PROJECT / relative).read_text(encoding="utf-8"))


def comparison():
    research = PROJECT / "results/metrics/phase6/research.json"
    timings = PROJECT / "results/metrics/phase6/benchmark.json"
    if research.is_file() and timings.is_file():
        row = json.loads(research.read_text(encoding="utf-8"))
        benchmark = json.loads(timings.read_text(encoding="utf-8"))
        existing = read_json("results/metrics/phase5/evaluation.json")["models"]
        return {key: {"metrics": metrics, "latency": benchmark[key],
                      "artifact_bytes": row["artifact_bytes"] if key == ENHANCED else existing[key]["artifact_bytes"]}
                for key, metrics in row["evaluation"].items() if key in MODELS}
    path = PROJECT / "results/metrics/phase5/evaluation.json"
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))["models"]
    existing = read_json("results/metrics/phase4/comparison.json")
    return {key: {"metrics": row, "latency": existing["latency"][key],
                  "artifact_bytes": (PROJECT / "checkpoints" / MODELS[key][1]).stat().st_size}
            for key, row in existing["validation_metrics"].items()}


def comparison_table(records):
    rows = []
    for model, record in records.items():
        name = MODELS[model][0]
        metrics = record["metrics"]
        rows.append({"Model": name, "AUROC": round(metrics["auroc"], 3),
                     "Balanced accuracy": round(metrics["balanced_accuracy"], 3),
                     "Recall": round(metrics["recall"], 3), "F1": round(metrics["f1"], 3),
                     "p95 CPU (ms)": round(record["latency"]["p95_ms"], 1),
                     "Artifact (MB)": round(record["artifact_bytes"] / 1e6, 2)})
    return pd.DataFrame(rows)


def graph(name, caption=None):
    path = GRAPHS / name
    if path.is_file():
        st.image(str(path), caption=caption, width="stretch")


def model_choice(key, *, only_anomaly=False):
    candidates = [model for model in MODELS
                  if not only_anomaly or model in ANOMALY or model == ENHANCED]
    discover = getattr(inspection, "loadable_models", None)
    if discover is not None:
        values = discover(candidates, get_model)
    else:
        values = []
        for model in candidates:
            try:
                get_model(model)
            except Exception:
                continue
            values.append(model)
    if not values:
        st.error("HOLD | No model checkpoints are available for this page.")
        st.stop()
    if ENHANCED in candidates and ENHANCED not in values:
        st.caption("Enhanced PatchCore is unavailable. You can still inspect with a loaded baseline.")
    preferred = "patchcore" if only_anomaly else "resnet18"
    default = values.index(preferred) if preferred in values else 0
    return st.selectbox("Inspection model", values, index=default,
                        format_func=lambda val: MODELS[val][0], key=key)


def sample_payload(row):
    try:
        return (PROJECT / row["image_path"]).read_bytes()
    except OSError:
        return b""


def show_prediction(summary, preview, result, *, localisation):
    if preview is not None and not localisation:
        st.image(preview, caption="Fabric input", width=420)
    decision = summary["decision"]
    if decision == "HOLD":
        st.error("HOLD | Inspection could not produce a valid decision.")
        st.caption(summary["error"])
        return
    label = summary["predicted_class"].upper()
    (st.success if decision == "PASS" else st.warning)(f"{decision} | {label}")
    model, score, threshold, elapsed = st.columns(4)
    model.metric("Model", MODELS[summary["model"]][0])
    score.metric(summary["score_type"], f'{summary["score"]:.4f}')
    threshold.metric("Decision threshold", f'{summary["threshold"]:.4f}')
    elapsed.metric("Inference", f'{summary["inference_seconds"] * 1000:.1f} ms')
    probability = summary.get("calibrated_defective_probability")
    if probability is not None:
        st.caption(f'Development-calibrated defect probability '
                   f'{probability:.1%}. '
                   'The inspection decision uses the frozen raw-score threshold.')
    if localisation:
        if not all(result.get(field) is not None for field in ("original_image", "heatmap", "overlay")):
            st.warning("The inspection decision is available. This response has no localisation images.")
            return
        st.caption("Exploratory anomaly localisation. Candidate boxes are visual aids. Pixel-level validation is pending.")
        columns = st.columns(3)
        for column, field, caption in zip(columns, ("original_image", "heatmap", "overlay"),
                                          ("Original fabric", "Anomaly heatmap", "Overlay"), strict=True):
            column.image(result[field], caption=caption, width="stretch")
        left, right = st.columns(2)
        for column, field in ((left, "heatmap"), (right, "overlay")):
            column.download_button(f"Download {field}", image_png(result[field]),
                                   file_name=f'{summary["model"]}_{field}.png', mime="image/png")
        regions = result.get("candidate_regions", [])
        if regions:
            st.dataframe(pd.DataFrame(regions), hide_index=True)
        else:
            st.caption("No candidate regions for this inspection.")


def inspection_page(key, *, localisation=False):
    st.header("Defect localisation" if localisation else "Fabric inspection")
    st.caption("Run a live inspection on a validation sample or your own fabric image.")
    model = model_choice(f"{key}_model", only_anomaly=localisation)
    compare = localisation and model == ENHANCED and st.checkbox("Also inspect with frozen PatchCore")
    source = st.radio("Image source", ("Normal validation sample", "Defective validation sample", "Upload image"),
                      horizontal=True, key=f"{key}_source")
    data = None
    if source == "Upload image":
        upload = st.file_uploader("Fabric image (JPEG or PNG, up to 10 MB)", type=["jpg", "jpeg", "png"],
                                  key=f"{key}_upload")
        if upload is not None:
            data = (upload.name, upload.getvalue())
    else:
        tag = "normal" if source.startswith("Normal") else "defective"
        subset = {row["sample_id"]: row for row in get_samples() if row["binary_label"] == tag}
        choice = st.selectbox("Validation image", list(subset), key=f"{key}_sample_{tag}",
                              format_func=lambda value: f'{value} | {subset[value]["texture"]}')
        data = (choice, subset[choice])
    if st.button("Inspect Fabric", type="primary", key=f"{key}_inspect"):
        if data is None:
            st.warning("Choose a fabric image before inspecting.")
        else:
            name, payload = data
            if isinstance(payload, dict):
                payload = sample_payload(payload)
            with st.spinner("Running local CPU inference..."):
                st.session_state[f"{key}_result"] = inspect_fabric(
                    name, payload, model, get_model, render=localisation)
                st.session_state[f"{key}_reference"] = inspect_fabric(
                    name, payload, "patchcore", get_model, render=True) if compare else None
    stored = st.session_state.get(f"{key}_result")
    if stored:
        st.caption(f'Last inspection | {stored[0]["image"]}')
        show_prediction(*stored, localisation=localisation)
    reference = st.session_state.get(f"{key}_reference")
    if reference and localisation:
        with st.expander("Frozen PatchCore on the same image", expanded=True):
            show_prediction(*reference, localisation=True)


def dashboard():
    st.header("Inspection overview")
    st.write("Run local image inspection and compare the frozen baselines and research candidate.")
    metrics = comparison()
    lead = max(metrics, key=lambda name: metrics[name]["metrics"]["auroc"])
    data = read_json("results/metrics/phase2_summary.json")
    columns = st.columns(4)
    columns[0].metric("Dataset images", f'{data["samples"]:,}')
    columns[1].metric("Fabric textures", "16")
    columns[2].metric("Compared models", str(len(metrics)))
    columns[3].metric(f"{MODELS[lead][0]} development AUROC", f'{metrics[lead]["metrics"]["auroc"]:.3f}')
    st.dataframe(comparison_table(metrics), hide_index=True)
    graph("phase6_auroc.png" if ENHANCED in metrics else "phase5_metrics.png",
          "Grouped development evaluation" if ENHANCED in metrics else "Common development validation set")
    st.info("Exploratory CP1 prototype. CP1 Gate 1 is pending. The results come from development validation images.")


def model_comparison():
    st.header("Model comparison")
    records = comparison()
    st.dataframe(comparison_table(records), hide_index=True)
    if ENHANCED in records:
        st.caption("Phase 6 compares all five models on the same separate development evaluation subset.")
        for first, second in (("phase6_roc.png", "phase6_precision_recall.png"),
                              ("phase6_latency.png", "phase6_confidence.png")):
            left, right = st.columns(2)
            with left:
                graph(first)
            with right:
                graph(second)
    with st.expander("Frozen Phase 5 comparison", expanded=ENHANCED not in records):
        for first, second in (("phase5_roc.png", "phase5_precision_recall.png"),
                              ("phase5_confusion.png", "phase5_latency.png"),
                              ("phase5_artifact_sizes.png", "phase5_confidence.png")):
            left, right = st.columns(2)
            with left:
                graph(first)
            with right:
                graph(second)


def batch_page():
    st.header("Batch inspection")
    st.caption("Simulate sequential inspection of up to 16 images using one saved model.")
    model = model_choice("batch_model")
    source = st.radio("Batch source", ("Validation samples", "Upload images"), horizontal=True, key="batch_source")
    if source == "Upload images":
        uploads = st.file_uploader("Fabric images (JPEG or PNG)", type=["jpg", "jpeg", "png"],
                                   accept_multiple_files=True, key="batch_upload")
        count = len(uploads)
    else:
        subset = {row["sample_id"]: row for row in get_samples()}
        suggested = [next(row["sample_id"] for row in subset.values() if row["binary_label"] == tag)
                     for tag in ("normal", "defective")]
        selected = st.multiselect("Validation images", list(subset), default=suggested,
                                  max_selections=16, key="batch_samples")
        count = len(selected)
    if st.button("Inspect Batch", type="primary"):
        if not 1 <= count <= 16:
            st.warning("Choose between 1 and 16 images.")
        else:
            items = ((upload.name, upload.getvalue()) for upload in uploads) if source == "Upload images" else (
                (value, sample_payload(subset[value])) for value in selected)
            started = perf_counter()
            with st.spinner("Inspecting images sequentially..."):
                st.session_state["batch_results"] = inspect_batch(items, model, get_model)
            st.session_state["batch_seconds"] = perf_counter() - started
    rows = st.session_state.get("batch_results")
    if rows:
        columns = st.columns(4)
        for column, label, value in zip(columns, ("Inspected", "Normal", "Defective", "HOLD"),
                                        (len(rows), *[sum(row["decision"] == decision for row in rows)
                                                      for decision in ("PASS", "REJECT", "HOLD")]), strict=True):
            column.metric(label, value)
        st.caption(f'Batch inspection time: {st.session_state["batch_seconds"]:.3f} s')
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        st.download_button("Download inspection CSV", csv_export(rows), "fabinspect_batch.csv", "text/csv")


def research_page():
    st.header("Dataset and research")
    data = read_json("results/metrics/phase2_summary.json")
    st.write(f'{data["samples"]:,} LangFabric images, with {data["labels"]["normal"]:,} normal and '
             f'{data["labels"]["defective"]:,} defective images.')
    for name in ("train", "validation"):
        row = data["partitions"][name]
        st.write(f'{name.title()} | {row["total"]:,} images: {row["labels"]["normal"]:,} normal, '
                 f'{row["labels"]["defective"]:,} defective')
    graph("textures.png", "Texture and binary label distribution")
    st.subheader("Research objectives")
    st.write("Compare candidate localisation against the frozen PatchCore reference under the same evidence and CPU budget. "
             "Evaluate multi-scale features and border handling through controlled ablations.")
    st.subheader("Limits and approvals")
    st.write("The RGB mask protocol and some defect labels remain unresolved. Acquisition lineage is insufficient for "
             "independent acceptance. CP1 Gate 1, local problem validation and scope approvals remain pending.")
    research = PROJECT / "results/metrics/phase6/research.json"
    if research.is_file():
        result = json.loads(research.read_text(encoding="utf-8"))
        st.subheader(f"Phase 6 ablation results | selected {result['variant']}")
        graph("phase6_ablation.png", "Grouped tuning results and frozen PatchCore reference")
        graph("phase6_tiny.png", "Caption-reported tiny defects across the development set")
        graph("phase6_localisation.png", "Exploratory standard and enhanced responses")
        graph("phase6_calibration.png", "Reliability on the separate development evaluation subset")
        progress = PROJECT / "results/metrics/phase6/kpi.json"
        if progress.is_file():
            st.dataframe(pd.DataFrame(json.loads(progress.read_text(encoding="utf-8"))),
                         hide_index=True)


def main():
    st.set_page_config(page_title="FabInspect AI", layout="wide", initial_sidebar_state="expanded")
    st.markdown(
        """<style>
        [data-testid="stSidebar"] {background:#142532;}
        [data-testid="stSidebar"] :is(h1,h2,h3,p,span,label) {color:#eff7fa;}
        [data-testid="stMetric"] {border:1px solid #8095a34d;border-radius:10px;padding:14px;}
        .block-container {padding-top:2.25rem;max-width:1340px;}
        </style>""", unsafe_allow_html=True,
    )
    st.sidebar.title("FabInspect AI")
    st.sidebar.caption("CP1 inspection console")
    page = st.sidebar.radio("Workspace", TITLES, label_visibility="collapsed")
    st.sidebar.caption("Local CPU demo | Development validation")
    st.title("FabInspect AI")
    st.caption("Intelligent Fabric Quality Inspection System")
    handlers = (dashboard, lambda: inspection_page("inspection"),
                lambda: inspection_page("localisation", localisation=True),
                model_comparison, batch_page, research_page)
    handlers[TITLES.index(page)]()


if __name__ == "__main__":
    main()
