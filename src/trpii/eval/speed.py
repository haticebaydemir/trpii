"""Measure how long detection takes.

    python -m trpii.eval.speed data/generated/dev_v3_clean.jsonl \
        --model models/berturk-v4 --model models/berturk-v4-int8

Times the whole pipeline (rules, model, dictionary) for texts of about 1 KB and 10 KB, one at a
time. The first runs are not counted. Close other programs first: they distort the result.
A PyTorch model uses the graphics card if there is one; --cpu measures it on the processor.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from itertools import cycle
from pathlib import Path

from trpii.pipeline import Detector, build_detector

SIZES = {"1 KB": 1024, "10 KB": 10_240}


def make_texts(texts: list[str], size: int, count: int) -> list[str]:
    """Join texts until each is ``size`` bytes long in UTF-8; all differ."""
    source, out = cycle(texts), []
    for _ in range(count):
        parts: list[str] = []
        while sum(len(p.encode()) + 1 for p in parts) < size:
            parts.append(next(source))
        joined = " ".join(parts).encode()[:size]
        out.append(joined.decode(errors="ignore"))
    return out


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(share * (len(ordered) - 1)))]


def measure(detector: Detector, texts: list[str], warmup: int = 5) -> tuple[float, float]:
    """(p50, p95) in milliseconds."""
    for text in texts[:warmup]:
        detector(text)
    times = []
    for text in texts:
        start = time.perf_counter()
        detector(text)
        times.append(1000 * (time.perf_counter() - start))
    return percentile(times, 0.5), percentile(times, 0.95)


def row_name(path: str | None) -> str:
    """The model and where it runs."""
    if path is None:
        return "model yok"
    if (Path(path) / "model.onnx").is_file():
        return f"{path} (CPU)"
    import torch

    return f"{path} ({'GPU' if torch.cuda.is_available() else 'CPU'})"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m trpii.eval.speed")
    ap.add_argument("source", type=Path)
    ap.add_argument("--model", action="append", default=[])
    ap.add_argument("--runs", type=int, default=100, help="1 KB texts; a third of it for 10 KB")
    ap.add_argument("--cpu", action="store_true", help="do not use the graphics card")
    a = ap.parse_args(argv)
    if a.cpu:
        os.environ["CUDA_VISIBLE_DEVICES"] = "-1"  # read when PyTorch is loaded
    lines = a.source.read_text(encoding="utf-8").split("\n")
    texts = [json.loads(line)["text"] for line in lines if line.strip()]
    runs = {"1 KB": a.runs, "10 KB": max(1, a.runs // 3)}
    samples = {name: make_texts(texts, size, runs[name]) for name, size in SIZES.items()}
    print(f"{platform.processor() or platform.machine()}, Python {platform.python_version()}\n")
    print("| ayar | " + " | ".join(f"{n} p50 | {n} p95" for n in samples) + " |")
    print("|---|" + "---|" * (2 * len(samples)))
    for path in [None, *a.model]:
        detector = build_detector(path)
        cells = [f"{ms:.1f} ms" for t in samples.values() for ms in measure(detector, t)]
        print(f"| {row_name(path)} | " + " | ".join(cells) + " |", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
