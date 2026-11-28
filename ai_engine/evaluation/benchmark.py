"""Comparable warm single-input CPU timing for frozen validation artifacts."""
import ctypes
from ctypes import wintypes
import os
from time import perf_counter, process_time

import numpy as np
import torch

from ai_engine.inference.anomaly import AnomalyPredictor, open_predictor
from ai_engine.inference.inspection import MODELS


class ProcessMemory(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
        (name, ctypes.c_size_t) for name in ("peak_rss", "rss", "peak_paged", "paged",
                                            "peak_nonpaged", "nonpaged", "pagefile", "peak_pagefile")
    ]


def working_set_bytes():
    if os.name != "nt":
        return None
    try:
        memory = ProcessMemory()
        memory.cb = ctypes.sizeof(memory)
        process = ctypes.windll.kernel32.GetCurrentProcess
        process.restype = wintypes.HANDLE
        read_memory = ctypes.windll.psapi.GetProcessMemoryInfo
        read_memory.argtypes = [wintypes.HANDLE, ctypes.POINTER(ProcessMemory), wintypes.DWORD]
        if read_memory(process(), ctypes.byref(memory), memory.cb):
            return int(memory.rss)
    except (AttributeError, OSError):
        pass
    return None


def paired_inputs(rows, count=30):
    if count < 30:
        raise ValueError("Require a minimum of 30 measured trials")
    sample = []
    for label, size in (("normal", count // 2), ("defective", count - count // 2)):
        eligible = [row for row in rows if row["binary_label"] == label]
        if len(eligible) < size:
            raise ValueError(f"Not enough {label} benchmark images")
        sample.extend(eligible[index] for index in np.linspace(0, len(eligible) - 1, size, dtype=int))
    return sample


def timing_summary(records):
    if not records:
        raise ValueError("No timing observations")
    times = [row["end_to_end_ms"] for row in records]
    if not np.isfinite(times).all() or min(times) < 0:
        raise ValueError("Invalid latency measurements")
    summary = {"mean_ms": float(np.mean(times)), "trials": len(times)}
    summary.update({f"p{p}_ms": float(np.percentile(times, p)) for p in (50, 95, 99)})
    for name in ("preprocess", "model", "postprocess"):
        summary[f"mean_{name}_ms"] = float(np.mean([row[f"{name}_ms"] for row in records]))
    rss = [row["working_set_bytes"] for row in records if row["working_set_bytes"] is not None]
    summary["peak_sampled_working_set_bytes"] = max(rss) if rss else None
    summary["cpu_one_core_percent"] = 100 * sum(row["process_cpu_ms"] for row in records) / sum(times)
    return summary


def benchmark(project, validation, *, trials=30, threads=6, models=None, predictor_factory=None):
    torch.set_num_threads(threads)
    cases = paired_inputs(validation, trials)
    results = {}
    for model, (_, artifact) in (MODELS if models is None else models).items():
        started = perf_counter()
        predictor = (open_predictor(project / "checkpoints" / artifact) if predictor_factory is None
                     else predictor_factory(model))
        load_ms = 1000 * (perf_counter() - started)
        options = {"timings": True}
        if isinstance(predictor, AnomalyPredictor):
            options["render"] = False
        for row in cases[:3]:
            predictor.predict(project / row["image_path"], **options)
        records = []
        for row in cases:
            cpu_start, start = process_time(), perf_counter()
            result = predictor.predict(project / row["image_path"], **options)
            elapsed, cpu = perf_counter() - start, process_time() - cpu_start
            stages = result["timings"]
            records.append({"sample_id": row["sample_id"], "end_to_end_ms": 1000 * elapsed,
                            "process_cpu_ms": 1000 * cpu, "working_set_bytes": working_set_bytes(),
                            **{f"{name}_ms": 1000 * stages[f"{name}_seconds"]
                               for name in ("preprocess", "model", "postprocess")}})
        results[model] = dict(timing_summary(records), load_ms=load_ms, observations=records)
        print(f"{model}: p95 {results[model]['p95_ms']:.1f} ms", flush=True)
        del predictor
    return results
