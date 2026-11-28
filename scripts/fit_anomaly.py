"""Smoke-test or fit the frozen reference anomaly baselines."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.training.anomaly import run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    project = Path.cwd()
    config = json.loads((project / "configs/phase4.json").read_text())
    run(project, config, args.smoke)
