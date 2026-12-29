"""List the errors behind the metrics: missed spans, false alarms, wrong label/boundary.

kullanım: python -m trpii.eval.errors --gold data/reviewed/test_c1c2.jsonl \\
              --pred data/pred_model.jsonl [--out hatalar.md] [--only leak]

With --model instead of --pred, the whole pipeline is run on the texts first.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from trpii.eval.run import load
from trpii.pipeline import THRESHOLD, Detector, build_detector

Span = dict[str, Any]


def _ov(a: Span, b: Span) -> bool:
    return bool(a["start"] < b["end"] and b["start"] < a["end"])


def classify(gold: list[Span], pred: list[Span]) -> list[tuple[str, Span | None, Span | None]]:
    """Each error as (kind, gold span, pred span). Kinds: kacirildi (missed),
    yanlis_alarm (false alarm), yanlis_tur (overlap, other label),
    sinir (same label, other boundaries)."""
    out: list[tuple[str, Span | None, Span | None]] = []
    used: set[int] = set()
    for g in gold:
        exact = [
            i for i, p in enumerate(pred)
            if (p["start"], p["end"], p["label"]) == (g["start"], g["end"], g["label"])
        ]  # fmt: skip
        if exact:
            used.add(exact[0])
            continue
        over = [i for i, p in enumerate(pred) if _ov(g, p)]
        if not over:
            out.append(("kacirildi", g, None))
            continue
        for i in over:
            used.add(i)
        p = pred[over[0]]
        out.append(("sinir" if p["label"] == g["label"] else "yanlis_tur", g, p))
    for i, p in enumerate(pred):
        if i not in used:
            out.append(("yanlis_alarm", None, p))
    return out


def _ctx(text: str, s: Span, width: int = 40) -> str:
    a, b = s["start"], s["end"]
    left = text[max(0, a - width) : a].replace("\n", " ")
    right = text[b : b + width].replace("\n", " ")
    return f"…{left}**[{text[a:b]}]**{right}…"


def predict(records: list[dict[str, Any]], detector: Detector) -> dict[str, dict[str, Any]]:
    return {
        r["id"]: {
            "spans": [
                {"start": s.start, "end": s.end, "label": s.label} for s in detector(r["text"])
            ]
        }
        for r in records
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", type=Path, required=True)
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--pred", type=Path)
    source.add_argument("--model")
    ap.add_argument("--threshold", type=float, default=THRESHOLD, help="--model ile: eşik")
    ap.add_argument("--drop", default="gecersiz")
    ap.add_argument("--only", choices=["all", "leak"], default="all",
                    help="leak: yalnız kişisel verisi sızan belgeler")  # fmt: skip
    ap.add_argument("--out", type=Path, default=None)
    a = ap.parse_args(argv)
    drop = tuple(x for x in a.drop.split(",") if x)
    records = load(a.gold)
    if a.pred:
        pmap = {r["id"]: r for r in load(a.pred)}
    else:
        pmap = predict(records, build_detector(a.model, threshold=a.threshold))
    counts: Counter[tuple[str, str]] = Counter()
    lines: list[str] = []
    for g in records:
        text = g["text"]
        dropped = [s for s in g["spans"] if any(s.get("attrs", {}).get(x) for x in drop)]
        gold = [s for s in g["spans"] if s not in dropped]
        pred = [s for s in pmap[g["id"]]["spans"] if not any(_ov(s, d) for d in dropped)]
        errs = classify(gold, pred)
        for kind, gs, ps in errs:
            counts[(kind, (gs or ps or {}).get("label", "?"))] += 1
        leak = any(k == "kacirildi" for k, _, _ in errs)
        if not errs or (a.only == "leak" and not leak):
            continue
        lines.append(f"### {g['id']}" + (" · SIZINTI" if leak else ""))
        for kind, gs, ps in errs:
            if kind == "kacirildi" and gs:
                lines.append(f"- kaçırıldı {gs['label']}: {_ctx(text, gs)}")
            elif kind == "yanlis_alarm" and ps:
                lines.append(f"- yanlış alarm {ps['label']}: {_ctx(text, ps)}")
            elif gs and ps:
                lines.append(
                    f"- {'sınır' if kind == 'sinir' else 'yanlış tür'}: "
                    f"altın {gs['label']} {text[gs['start'] : gs['end']]!r} → "
                    f"tahmin {ps['label']} {text[ps['start'] : ps['end']]!r}"
                )
        lines.append("")
    summary = ["## hata özeti", "", "| tür | hata | sayı |", "|---|---|---|"]
    summary += [f"| {lab} | {k} | {n} |" for (k, lab), n in counts.most_common()]
    report = "\n".join([*summary, "", *lines])
    if a.out:
        a.out.write_text(report + "\n", encoding="utf-8")
        print(f"yazıldı: {a.out}")
    print(report if not a.out else "\n".join(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
