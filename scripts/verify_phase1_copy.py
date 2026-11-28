"""Compare a copied Phase 1 dataset and charter with the original audit."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=Path.cwd())
    parser.add_argument("--dataset-root", type=Path)
    args = parser.parse_args()
    project = args.project.resolve()
    root = args.dataset_root or project / "dataset/raw"
    evidence = project / "results/dataset_verification"
    expected = json.loads((evidence / "file_sha256.json").read_text(encoding="utf-8"))
    summary = json.loads((evidence / "summary.json").read_text(encoding="utf-8"))
    if not expected or len(expected) != summary["file_count"]:
        parser.error("The saved Phase 1 checksum inventory is missing or inconsistent.")
    actual = {path.relative_to(root).as_posix(): digest(path)
              for path in root.rglob("*") if path.is_file()}
    missing = sorted(expected.keys() - actual.keys())
    extra = sorted(actual.keys() - expected.keys())
    changed = sorted(key for key in expected.keys() & actual.keys() if expected[key] != actual[key])
    charter = digest(project / "documentation/CAPSTONE_CHARTER.md")
    charter_matches = charter == summary["charter_sha256"]
    print(json.dumps(dict(files_hashed=len(actual), missing=missing, extra=extra,
                          changed=changed, charter_sha256=charter,
                          charter_matches=charter_matches), indent=2))
    return int(bool(missing or extra or changed or not charter_matches))


if __name__ == "__main__":
    raise SystemExit(main())

