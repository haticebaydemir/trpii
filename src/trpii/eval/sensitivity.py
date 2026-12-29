"""How much less leaks, and how much more is masked needlessly, when the model is less strict.

    python -m trpii.eval.sensitivity data/generated/dev_v3_clean.jsonl \
        --external data/external/dialogpii --model models/berturk-v4 --out data/sensitivity.md

Give several models to see whether the best threshold depends on the training seed. Every row
is one ``threshold`` of the model (see trpii/model/infer.py). Only development data is read.
"Gereksiz" counts the masked words that nobody annotated, for every 1000 words.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any

from trpii.eval import ablation, external
from trpii.eval.speech import read_jsonl, recall
from trpii.model.infer import _Detector, load_model
from trpii.pipeline import Detector, build_detector

Item = dict[str, Any]
Row = Callable[[Detector, list[Item]], list[str]]
THRESHOLDS = [None, 0.1, 0.05, 0.02, 0.01, 0.005, 0.002, 0.001]


def needless(detector: Detector, items: list[Item]) -> float:
    """Masked words outside every annotated span, for 1000 words."""
    words = masked = 0
    for item in items:
        spans = detector(item["text"])
        for m in re.finditer(r"\w+", item["text"]):
            words += 1
            hit = any(s.start < m.end() and m.start() < s.end for s in spans)
            known = any(g["start"] < m.end() and m.start() < g["end"] for g in item["spans"])
            masked += hit and not known
    return 1000 * masked / max(1, words)


def own_row(detector: Detector, gold: list[Item]) -> list[str]:
    f1, _, leak = ablation.score(detector, gold)
    return [f"{f1:.3f}", f"{leak:.3f}", f"{needless(detector, gold):.1f}"]


def external_row(detector: Detector, items: list[Item]) -> list[str]:
    counts = external.score(items, detector)["counts"]
    total: Counter[str] = sum(
        (c for label, c in counts.items() if label not in external.NOT_IN_TOTAL), Counter()
    )
    people = counts.get("KISI", Counter())
    return [f"{recall(total):.3f}", f"{recall(people):.3f}", f"{needless(detector, items):.1f}"]


OWN = ["F1", "belge sızıntı oranı ↓", "gereksiz ↓"]
OTHER = ["tam maskelenen", "kişi adı", "gereksiz ↓"]


def table(model: _Detector, items: list[Item], speech: bool, columns: list[str], row: Row) -> str:
    # The network runs once for every text; only the decision changes between the rows.
    network = model.probabilities
    model.probabilities = cache(network)  # type: ignore[method-assign]
    lines = ["| eşik | " + " | ".join(columns) + " |", "|---|" + "---|" * len(columns)]
    for threshold in THRESHOLDS:
        model.threshold = threshold
        detector = cache(build_detector(model, speech=speech))
        name = "yok" if threshold is None else f"{threshold:g}"
        lines.append(f"| {name} | " + " | ".join(row(detector, items)) + " |")
    model.probabilities = network  # type: ignore[method-assign]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m trpii.eval.sensitivity")
    ap.add_argument("gold", type=Path)
    ap.add_argument("--external", type=Path)
    ap.add_argument("--model", action="append", required=True)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)

    sets: list[tuple[str, list[Item], bool, list[str], Row]] = [
        (a.gold.name, read_jsonl(a.gold), False, OWN, own_row)
    ]
    if a.external:
        for name, title, speech in (
            ("yazi_dev", "DialogPII, yazılı", False),
            ("konusma_dev", "DialogPII, konuşma dökümü", True),
        ):
            items = read_jsonl(a.external / f"{name}.jsonl")
            sets.append((title, items, speech, OTHER, external_row))

    parts = []
    for path in a.model:
        model = load_model(path)
        assert isinstance(model, _Detector)
        for title, items, speech, columns, row in sets:
            parts.append(f"## {path} · {title}: {len(items)} metin\n\n")
            parts[-1] += table(model, items, speech, columns, row)
            print(parts[-1] + "\n", flush=True)
            if a.out:  # after every table, so that stopping early does not lose the others
                a.out.write_text("\n\n".join(parts) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
