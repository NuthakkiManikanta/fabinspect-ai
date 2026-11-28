"""Start or reuse the local FabInspect services on Windows."""
import argparse
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
from time import monotonic, sleep
from urllib.error import URLError
from urllib.request import build_opener, ProxyHandler
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
RUNTIME = ROOT / "runtime"
API = "http://127.0.0.1:8000"
WEB = "http://127.0.0.1:5173"
HTTP = build_opener(ProxyHandler({}))


def get(url):
    try:
        with HTTP.open(url, timeout=8) as response:
            return response.read().decode()
    except (OSError, URLError):
        return ""


def has_api():
    body = get(API + "/openapi.json")
    try:
        return "/api/v1/research" in json.loads(body)["paths"]
    except (ValueError, KeyError, TypeError):
        return False


def has_web():
    return '<title>FabInspect AI | Inspection Console</title>' in get(WEB + "/")


def start(port, name, probe, command, cwd, env):
    if probe():
        return None
    with socket.socket() as check:
        try:
            check.bind(("127.0.0.1", port))
        except OSError as error:
            raise RuntimeError(f"Port {port} is occupied. Free it before retrying.") from error
    with (RUNTIME / f"{name}.log").open("ab") as log:
        return subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=log, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW)


def wait_for(probe, process, name):
    cutoff = monotonic() + 120
    while monotonic() < cutoff:
        if probe():
            return
        if process and process.poll() is not None:
            break
        sleep(.5)
    raise RuntimeError(f"{name} is unavailable. Check {RUNTIME / (name + '.log')}.")


def main():
    options = argparse.ArgumentParser()
    options.add_argument("-NoBrowser", "--no-browser", action="store_true")
    args = options.parse_args()
    env = os.environ.copy()
    if env.get("FABINSPECT_NODE_HOME"):
        env["PATH"] = env["FABINSPECT_NODE_HOME"] + os.pathsep + env["PATH"]
    if not shutil.which("npm.cmd", path=env["PATH"]):
        raise RuntimeError("npm.cmd was not found. Install Node.js or set FABINSPECT_NODE_HOME.")
    if not (FRONTEND / "node_modules/vite/package.json").is_file():
        raise RuntimeError(f"Run npm ci in {FRONTEND} first.")
    RUNTIME.mkdir(exist_ok=True)
    api = start(8000, "api", has_api, [sys.executable, "-B", "-m", "uvicorn",
                "backend.main:app", "--host", "127.0.0.1", "--port", "8000", "--no-access-log"], ROOT, env)
    wait_for(lambda: '"ready"' in get(API + "/ready") and has_api(), api, "api")
    env["FABINSPECT_DEV_API"] = API
    web = start(5173, "frontend", has_web, [env.get("ComSpec", "cmd.exe"), "/d", "/c", "npm.cmd run dev"],
                FRONTEND, env)
    wait_for(has_web, web, "frontend")
    wait_for(lambda: '"ok"' in get(WEB + "/health"), web, "frontend")
    print(f"FabInspect AI is ready at {WEB}")
    if not args.no_browser:
        webbrowser.open(WEB)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError) as error:
        sys.exit(str(error))

