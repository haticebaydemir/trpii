"""What each layer adds, and how much the result depends on the training seed.

    python -m trpii.eval.ablation data/generated/dev_v3_clean.jsonl \
        --model models/berturk-v4 --model models/berturk-s43 --model models/berturk-s44

Give models that differ only in their seed: rows that use a model show the mean and the standard
deviation over them. ``--out`` also writes the tables to a file.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from statistics import mean, stdev
from typing import Any

from trpii.eval.metrics import evaluate
from trpii.pipeline import Detector, build_detector
from trpii.resolve.merge import resolve
from trpii.types import Span

Record = dict[str, Any]
Scores = tuple[float, float, float]  # F1, masked characters, documents with a leak

FULL = "kurallar + model + sözlük + düşük eşik (varsayılan)"


def model_only(path: str) -> Detector:
    """The network alone, with all of its labels."""
    from trpii.model.infer import ModelDetector

    model = ModelDetector(path, labels=None)

    def run(text: str) -> list[Span]:
        return resolve(model.detect(text))

    return run


WITHOUT_MODEL: dict[str, Callable[[], Detector]] = {
    "yalnız kurallar": lambda: build_detector(lexicon=False),
    "kurallar + sözlük": build_detector,
}
WITH_MODEL: dict[str, Callable[[str], Detector]] = {
    "yalnız model": model_only,
    "kurallar + model": lambda path: build_detector(path, lexicon=False, threshold=None),
    "kurallar + model + sözlük": lambda path: build_detector(path, threshold=None),
    FULL: build_detector,
}


def score(detector: Detector, gold: list[Record]) -> Scores:
    pred = []
    for r in gold:
        spans = [
            {"start": s.start, "end": s.end, "label": s.label, "attrs": {}}
            for s in detector(r["text"])
        ]
        pred.append({"id": r["id"], "text": r["text"], "spans": spans})
    res = evaluate(gold, pred, drop_attrs=("gecersiz",), bootstrap=0)
    return res["micro_exact"].f1, res["char_recall"], res["doc_leak"]


def cell(values: list[float]) -> str:
    if len(values) == 1:
        return f"{values[0]:.3f}"
    return f"{mean(values):.3f} ± {stdev(values):.3f}"


def table(first: str, rows: list[tuple[str, list[Scores]]]) -> str:
    lines = [f"| {first} | micro F1 | karakter maskeleme recall | belge sızıntı oranı ↓ |"]
    lines.append("|---|---|---|---|")
    for name, runs in rows:
        lines.append(f"| {name} | " + " | ".join(cell(list(v)) for v in zip(*runs, strict=True)))
        lines[-1] += " |"
    return "\n".join(lines)


def load(path: Path) -> list[Record]:
    lines = path.read_text(encoding="utf-8").split("\n")
    return [json.loads(line) for line in lines if line.strip()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m trpii.eval.ablation")
    ap.add_argument("gold", nargs="+", type=Path)
    ap.add_argument("--model", action="append", default=[])
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    golds = {path: load(path) for path in a.gold}

    layers: dict[Path, list[tuple[str, list[Scores]]]] = {path: [] for path in golds}
    seeds: dict[Path, list[tuple[str, list[Scores]]]] = {path: [] for path in golds}
    for name, build in WITHOUT_MODEL.items():
        detector = build()
        for path, gold in golds.items():
            layers[path].append((name, [score(detector, gold)]))
    for name, build_with in WITH_MODEL.items() if a.model else ():
        for path in golds:
            layers[path].append((name, []))
        for model in a.model:
            print(f"{name}: {model}", file=sys.stderr, flush=True)
            detector = build_with(model)
            for path, gold in golds.items():
                result = score(detector, gold)
                layers[path][-1][1].append(result)
                if name == FULL:
                    seeds[path].append((model, [result]))

    parts = []
    for path, gold in golds.items():
        parts.append(f"## {path.name}: {len(gold)} örnek\n\n{table('ayar', layers[path])}")
        if len(a.model) > 1:
            parts.append(table(f"model ({FULL})", seeds[path]))
    text = "\n\n".join(parts) + "\n"
    if a.out:
        a.out.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
