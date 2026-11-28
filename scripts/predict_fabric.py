"""Predict one fabric image with a saved classifier or anomaly reference."""
import argparse
import json
from pathlib import Path
import sys

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.inference.anomaly import AnomalyPredictor, open_predictor, save_visuals, scalar_result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("image", type=Path)
    parser.add_argument("--heatmap-dir", type=Path)
    args = parser.parse_args()
    torch.set_num_threads(6)
    try:
        predictor = open_predictor(args.checkpoint)
        if isinstance(predictor, AnomalyPredictor):
            result = predictor.predict(args.image, render=bool(args.heatmap_dir))
            if args.heatmap_dir:
                save_visuals(result, args.heatmap_dir)
        else:
            if args.heatmap_dir:
                raise ValueError("This classifier does not produce spatial heatmaps")
            result = predictor.predict(args.image)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(2, f"Prediction failed: {error}\n")
    print(json.dumps(scalar_result(result), indent=2))


if __name__ == "__main__":
    main()
