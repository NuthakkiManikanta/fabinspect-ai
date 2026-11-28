"""Measure actual loopback HTTP with the frozen Phase 13 benchmark uploads."""
import json
import os
from pathlib import Path
import platform
import secrets
import socket
import subprocess
import sys
from time import perf_counter, sleep
from uuid import uuid4

import httpx
import psutil

from backend.config import PROJECT
from backend.database import Database
from backend.security import add_user
from scripts.benchmark_phase12 import distribution
from scripts.evaluate_phase13 import manifest, write


def main():
    runtime = PROJECT / "runtime" / ("phase13-http-" + uuid4().hex)
    runtime.mkdir()
    password = secrets.token_urlsafe(24)
    db = Database(runtime / "fabinspect.sqlite3")
    db.initialize()
    with db.transaction() as session:
        add_user(session, "phase13-benchmark", password, "OPERATOR")
    db.engine.dispose()
    rows = manifest("validation")
    fixtures = [r for r in rows if r["binary_label"] == "normal"][:15]
    fixtures += [r for r in rows if r["binary_label"] == "defective"][:15]
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    start = perf_counter()
    process = subprocess.Popen([sys.executable, "-B", "-m", "uvicorn", "backend.main:app",
                                "--host", "127.0.0.1", "--port", str(port), "--no-access-log"],
                               cwd=PROJECT, env={**os.environ, "FABINSPECT_RUNTIME": str(runtime)},
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=30, trust_env=False) as client:
            for _ in range(200):
                try:
                    if client.get("/ready", timeout=.75).is_success:
                        break
                except httpx.HTTPError:
                    pass
                if process.poll() is not None:
                    raise RuntimeError("Isolated API exited during startup")
                sleep(.1)
            else:
                raise TimeoutError("Isolated API readiness timed out")
            ready_seconds = perf_counter() - start
            token = client.post("/api/v1/auth/login", json={"username":"phase13-benchmark","password":password})
            token.raise_for_status()
            auth = {"Authorization":"Bearer "+token.json()["access_token"]}

            def upload(row):
                path = PROJECT / row["image_path"]
                data = path.read_bytes()
                request_start = perf_counter()
                response = client.post("/api/v1/inspections", headers=auth, data={"mode":"complete"},
                                       files={"image": (path.name, data, "image/jpeg")})
                seconds = perf_counter() - request_start
                response.raise_for_status()
                record = response.json()
                assert record["decision"] in {"PASS","REJECT"}
                return {"sample":path.name,"seconds":seconds,"decision":record["decision"],
                        "database_seconds":record["database_seconds"]}

            first = upload(fixtures[15])
            samples = [upload(row) for row in fixtures]
            write("http", {"ready_seconds":ready_seconds,"first_defective_request":first,"warm_uploads":samples,
                           "warm_summary":distribution([r["seconds"] for r in samples]),
                           "cpu":platform.processor(),"logical_cpus":psutil.cpu_count(),
                           "host_memory_bytes":psutil.virtual_memory().total})
    finally:
        process.terminate()
        process.wait(timeout=15)


if __name__ == "__main__":
    main()
