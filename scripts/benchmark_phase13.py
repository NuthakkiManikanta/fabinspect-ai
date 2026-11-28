"""Repeat the frozen Phase 12 performance protocol without replacing prior evidence."""
import json
from scripts import benchmark_phase12 as benchmark


def save(name,data):
    target=benchmark.EVIDENCE/name.replace("phase12-after","phase13")
    target.write_text(json.dumps(data,indent=2),encoding="utf-8")


if __name__=="__main__":
    benchmark.write=save
    benchmark.main("after")
