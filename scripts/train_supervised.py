"""Train one exploratory classifier on LangFabric development data."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ai_engine.training.supervised import train


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=("cnn", "resnet18"))
    parser.add_argument("--config", type=Path, default=Path("configs/phase3.json"))
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--train-limit", type=int)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    if args.train_limit is not None:
        config[args.model]["train_limit"] = args.train_limit
    path = train(Path.cwd(), args.model, config, resume=args.resume, smoke=args.smoke)
    print(path.relative_to(Path.cwd()))


if __name__ == "__main__":
    main()
