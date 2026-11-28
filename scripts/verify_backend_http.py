"""Verify real loopback HTTP using an isolated SQLite database and validation images."""
from collections import Counter
from io import BytesIO
import json
import os
from pathlib import Path
from secrets import token_urlsafe
from shutil import rmtree
import subprocess
import socket
import sys
from time import perf_counter, sleep
from uuid import uuid4

import httpx
import numpy as np
import psutil
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.evaluation.benchmark import paired_inputs
from ai_engine.inference.inspection import AVAILABLE_MODELS, validation_samples
from backend.config import PROJECT
from backend.database import Database
from backend.security import add_user

V1 = "/api/v1"


def collect(client):
    def checked(result, status=200):
        if result.status_code != status:
            raise RuntimeError(f"Unexpected status {result.status_code} for {result.request.url.path}: {result.text[:600]}")
        return result

    checked(client.get("/health"))
    checked(client.get("/ready"))
    assert "Swagger UI" in checked(client.get("/docs")).text
    openapi = checked(client.get("/openapi.json")).json()
    return openapi


def run():
    runtime = PROJECT / "runtime" / ("verification-" + uuid4().hex)
    runtime.mkdir(parents=True)
    db = Database(runtime / "fabinspect.sqlite3")
    db.initialize()
    passwords = {role: token_urlsafe(24) for role in ("ADMIN", "OPERATOR", "VIEWER")}
    with db.transaction() as session:
        for role, password in passwords.items():
            add_user(session, role.lower(), password, role)
    db.engine.dispose()
    env = {**os.environ, "FABINSPECT_RUNTIME": str(runtime)}
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    process = subprocess.Popen([sys.executable, "-B", "-m", "uvicorn", "backend.main:app",
                                "--host", "127.0.0.1", "--port", str(port), "--no-access-log"],
                               cwd=PROJECT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    out = PROJECT / "results/evidence"
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=40, trust_env=False) as client:
            for _ in range(80):
                try:
                    if client.get("/health", timeout=.5).is_success:
                        break
                except httpx.HTTPError:
                    pass
                sleep(.25)
            openapi = collect(client)
            tokens = {}
            for role, password in passwords.items():
                response = client.post(V1 + "/auth/login", json={"username": role.lower(), "password": password})
                response.raise_for_status()
                tokens[role] = {"Authorization": "Bearer " + response.json()["access_token"]}
            assert client.get(V1 + "/inspections").status_code == 401
            assert client.get(V1 + "/users", headers=tokens["OPERATOR"]).status_code == 403
            assert client.get(V1 + "/auth/me", headers=tokens["VIEWER"]).json()["role"] == "VIEWER"
            auth = tokens["OPERATOR"]
            start = perf_counter()
            listing = client.get(V1 + "/models", headers=auth)
            model_discovery_ms = 1000 * (perf_counter()-start)
            listing.raise_for_status()
            registry = {row["id"]: row for row in listing.json()}
            assert all(registry[key]["available"] for key in AVAILABLE_MODELS)
            samples = validation_samples(PROJECT)
            normal = next(row for row in samples if row["binary_label"] == "normal")
            defect = next(row for row in samples if row["binary_label"] == "defective")
            pair = []
            for source, fmt in ((normal, "jpeg"), (defect, "png")):
                data = (PROJECT / source["image_path"]).read_bytes()
                if fmt == "png":
                    with Image.open(BytesIO(data)) as image:
                        png = BytesIO()
                        image.save(png, "PNG")
                    data = png.getvalue()
                pair.append((source, fmt, data))

            def upload(model, sample, fmt, data, *, localisation=True):
                start = perf_counter()
                response = client.post(V1 + "/inspections", headers=auth,
                                       data={"model": model, "localisation": str(localisation).lower()},
                                       files={"image": (sample["sample_id"] + "." + fmt, data, "image/" + fmt)})
                elapsed = perf_counter() - start
                response.raise_for_status()
                row = response.json()
                assert response.headers.get("x-request-id") == row["request_id"]
                assert row["decision"] in ("PASS", "REJECT") and row["threshold"] == registry[model]["threshold"]
                assert row["decision"] == ("REJECT" if row["score"] >= row["threshold"] else "PASS")
                return row, elapsed

            proof = []
            for model in AVAILABLE_MODELS:
                for sample, fmt, data in pair:
                    row, _ = upload(model, sample, fmt, data)
                    fetched = client.get(V1 + "/inspections/" + row["id"], headers=auth)
                    fetched.raise_for_status()
                    assert fetched.json()["decision"] == row["decision"]
                    if registry[model]["localisation"]:
                        for key in ("heatmap", "overlay", "raw_map"):
                            client.get(row[key], headers=auth).raise_for_status()
                            assert client.get(row[key]).status_code == 401
                    proof.append({**row, "validation_label": sample["binary_label"], "format": fmt})
            files = [("images", ("normal.jpg", pair[0][2], "image/jpeg")),
                     ("images", ("corrupt.jpg", b"bad image", "image/jpeg"))]
            assert client.post(V1 + "/inspections/batch", headers=tokens["VIEWER"], files=files).status_code == 403
            mixed = client.post(V1 + "/inspections/batch", headers=auth, files=files)
            mixed.raise_for_status()
            batch = mixed.json()
            assert batch["counts"] == {"PASS": 1, "REJECT": 0, "HOLD": 1}
            csv = client.get(V1 + f"/exports/batches/{batch['id']}.csv", headers=auth)
            csv.raise_for_status()
            assert "invalid_image" in csv.text
            assert client.get(V1 + "/analytics/summary", headers=auth).json()["total"] == 12

            inputs = [(row, (PROJECT / row["image_path"]).read_bytes()) for row in paired_inputs(samples)]
            benchmark = {}
            for model in AVAILABLE_MODELS:
                for sample, data in inputs[:3]:
                    upload(model, sample, "jpeg", data, localisation=False)
                rows = []
                for sample, data in inputs:
                    row, seconds = upload(model, sample, "jpeg", data, localisation=False)
                    rss = sum(child.memory_info().rss for child in psutil.Process(process.pid).children(recursive=True))
                    rss += psutil.Process(process.pid).memory_info().rss
                    rows.append({"sample_id": sample["sample_id"], "http_seconds": seconds,
                                 "inference_seconds": row["inference_seconds"],
                                 "processing_seconds": row["processing_seconds"],
                                 "database_seconds": row["database_seconds"], "stages": row["timings"],
                                 "process_tree_rss_bytes": rss})
                elapsed = [row["http_seconds"] for row in rows]
                benchmark[model] = {"trials": len(rows), "http_p50_ms": 1000*float(np.percentile(elapsed, 50)),
                                    "http_p95_ms": 1000*float(np.percentile(elapsed, 95)),
                                    "inference_p95_ms": 1000*float(np.percentile([row["inference_seconds"] for row in rows], 95)),
                                    "sequential_per_second": len(rows)/sum(elapsed),
                                    "max_sample_rss_bytes": max(row["process_tree_rss_bytes"] for row in rows),
                                    "observations": rows}
                print(model, round(benchmark[model]["http_p95_ms"], 1), "ms HTTP p95", flush=True)
            assert client.post(V1 + "/auth/logout", headers=auth).status_code == 204
            assert client.get(V1 + "/auth/me", headers=auth).status_code == 401

        (out / "phase7-openapi.json").write_text(json.dumps(openapi, indent=2), encoding="utf-8")
        (out / "phase7-http.json").write_text(json.dumps({
            "verification_port": port, "isolated": True, "model_discovery_ms": model_discovery_ms,
            "swagger_http": True, "valid_images": proof, "mixed_batch": batch,
            "authorisation_logout_and_analytics": True, "artifact_downloads": True, "batch_csv": True,
            "benchmark": benchmark, "benchmark_mode": "image decision and persistence; localisation disabled",
        }, indent=2), encoding="utf-8")
    finally:
        children = psutil.Process(process.pid).children(recursive=True) if process.poll() is None else []
        for child in children:
            try:
                child.terminate()
            except psutil.NoSuchProcess:
                pass
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        psutil.wait_procs(children, timeout=5)
        # Close the venv launcher's child on Windows before removing the isolated data.
        for _ in range(20):
            try:
                rmtree(runtime)
                break
            except PermissionError:
                sleep(.25)


if __name__ == "__main__":
    run()
