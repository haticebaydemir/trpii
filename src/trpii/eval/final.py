"""The last measurement: test set, speech test and the kept half of DialogPII, each once.

    python -m trpii.eval.final --model models/berturk-v5-s42 --model models/berturk-v5-s43 \
        --model models/berturk-v5-s44 --small models/berturk-v5-s42-int8 --out data/final.md

Fixed before the results were seen:

- Nothing in detection is changed afterwards, whatever comes out.
- The number to report is the mean over the training seeds. The first model is the one that is
  published; it was picked by its seed, not by a result.
- The threshold is the default of the library. It was chosen on the development data.

Mistakes are neither shown nor written, and the command refuses to run when ``--out`` exists.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from trpii.eval import external, speech
from trpii.eval.ablation import cell, load
from trpii.eval.metrics import evaluate
from trpii.eval.run import report as type_table
from trpii.pipeline import THRESHOLD, Detector, build_detector

Row = tuple[float, float, float]  # value and its 95% interval
Results = dict[str, list[Row]]  # one row for each model

TESTS = {"250 örnek": "test_all.jsonl", "kurallar yazılırken görülmemiş 130 örnek": "test_v3.jsonl"}


def on_texts(detector: Detector, gold: list[dict[str, Any]], bootstrap: int = 1000) -> Any:
    pred = []
    for r in gold:
        spans = [
            {"start": s.start, "end": s.end, "label": s.label, "attrs": {}}
            for s in detector(r["text"])
        ]
        pred.append({"id": r["id"], "text": r["text"], "spans": spans})
    return evaluate(gold, pred, drop_attrs=("gecersiz",), bootstrap=bootstrap)


def rows_of(res: Any) -> dict[str, Row]:
    ci = res["ci"]
    return {
        "micro F1 ↑": (res["micro_exact"].f1, *ci["micro_exact_f1"]),
        "karakter maskeleme recall ↑": (res["char_recall"], *ci["char_recall"]),
        "belge sızıntı oranı ↓": (res["doc_leak"], *ci["doc_leak"]),
    }


def on_speech(detector: Detector, folder: Path) -> dict[str, Any]:
    heard = {x["id"]: x["text"] for x in speech.read_jsonl(folder / "transcripts.jsonl")}
    items = [x for x in speech.read_jsonl(folder / "items.jsonl") if x["id"] in heard]
    return speech.score(items, heard, detector)


def table(results: Results, seeds: int, small: bool) -> str:
    """The mean over the seeds, then the published model and its small version with intervals."""
    head = [f"{seeds} tohumun ortalaması", "yayınlanacak model"] + ["INT8"] * small
    lines = ["| ölçü | " + " | ".join(head) + " |", "|---|" + "---|" * len(head)]
    for name, rows in results.items():
        shown = [rows[0], *rows[seeds:]]
        cells = [cell([r[0] for r in rows[:seeds]])]
        cells += [f"{v:.3f} [{low:.3f}, {high:.3f}]" for v, low, high in shown]
        lines.append(f"| {name} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m trpii.eval.final")
    ap.add_argument("--model", action="append", required=True)
    ap.add_argument("--small", help="the INT8 version of the first model")
    ap.add_argument("--tests", type=Path, default=Path("data/reviewed"))
    ap.add_argument("--speech", type=Path, default=Path("data/speech/test"))
    ap.add_argument("--dialogs", type=Path, default=Path("data/external/dialogpii"))
    ap.add_argument("--out", type=Path, default=Path("data/final.md"))
    a = ap.parse_args(argv)
    if a.out.exists():
        print(f"{a.out} var: son test bir kez yapılır.", file=sys.stderr)
        return 1

    # Everything is looked up before the first result, so that nothing missing stops it halfway.
    models = a.model + [a.small] * bool(a.small)
    needed = [*map(Path, models), a.speech / "items.jsonl", a.speech / "transcripts.jsonl"]
    if missing := [str(path) for path in needed if not path.exists()]:
        print("bulunamadı: " + ", ".join(missing), file=sys.stderr)
        return 1
    golds = {title: load(a.tests / name) for title, name in TESTS.items()}
    dialogs = {
        title: (load(a.dialogs / f"{name}_final.jsonl"), spoken)
        for title, name, spoken in (
            ("yazılı", "yazi", False),
            ("konuşma dökümü, yazı modu", "konusma", False),
            ("konuşma dökümü, konuşma modu", "konusma", True),
        )
    }

    tests: dict[str, Results] = {title: {} for title in golds}
    talk: Results = {}
    others: Results = {}
    details: list[str] = []
    for n, model in enumerate(models):
        print(f"{n + 1}/{len(models)}: {model}", file=sys.stderr, flush=True)
        written, spoken = build_detector(model), build_detector(model, speech=True)
        for title, gold in golds.items():
            res = on_texts(written, gold)
            for name, row in rows_of(res).items():
                tests[title].setdefault(name, []).append(row)
            if n == 0:
                details.append(type_table(res, f"{title}, yayınlanacak model"))
        for mode, detector in (("yazı modu", written), ("konuşma modu", spoken)):
            res = on_speech(detector, a.speech)
            total: Counter[str] = sum(res["counts"].values(), Counter())
            row = (speech.recall(total), *speech.interval(res["docs"]))
            talk.setdefault(f"tam yakalama, {mode} ↑", []).append(row)
            if n == 0:
                details.append(speech.report(f"konuşma testi, {mode}, yayınlanacak model", res))
        for title, (items, is_spoken) in dialogs.items():
            res = external.score(items, spoken if is_spoken else written)
            counted = [c for k, c in res["counts"].items() if k not in external.NOT_IN_TOTAL]
            row = (
                speech.recall(sum(counted, Counter())),
                *speech.interval(res["dialogs"]),
            )
            others.setdefault(f"tam maskelenen, {title} ↑", []).append(row)
            if n == 0:
                details.append(
                    external.report(f"DialogPII final, {title}, yayınlanacak model", res)
                )

    seeds, small = len(a.model), bool(a.small)
    parts = [f"# Son test\n\nEşik {THRESHOLD}. Köşeli parantez içi: %95 güven aralığı."]
    parts += [f"## Test seti, {t}\n\n{table(r, seeds, small)}" for t, r in tests.items()]
    parts.append(f"## Konuşma testi\n\n{table(talk, seeds, small)}")
    parts.append(f"## DialogPII, saklanan yarı\n\n{table(others, seeds, small)}")
    text = "\n\n".join(p.strip() for p in parts + details) + "\n"
    a.out.write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
