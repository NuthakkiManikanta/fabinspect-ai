"""Run the predefined Phase 6 research experiment."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.training.enhanced import run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    project = Path.cwd()
    run(project, json.loads((project / "configs/phase6.json").read_text()), args.smoke)
