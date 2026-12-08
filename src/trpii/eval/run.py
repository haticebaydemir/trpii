"""Score a predictions JSONL file against a gold JSONL file.

kullanım: python -m trpii.eval.run --gold data/reviewed/test_c1c2.jsonl --pred tahmin.jsonl
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from trpii.eval.metrics import evaluate


def load(path: Path) -> list[dict[str, Any]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def report(res: dict[str, Any], title: str) -> str:
    ci = res.get("ci", {})

    def c(k: str) -> str:
        lo, hi = ci.get(k, (float("nan"), float("nan")))
        return f"[{lo:.3f}, {hi:.3f}]"

    rows = [
        ("micro F1 (tam)", res["micro_exact"].f1, "micro_exact_f1"),
        ("micro F1 (örtüşme)", res["micro_overlap"].f1, "micro_overlap_f1"),
        ("tür bağımsız F1", res["typeless"].f1, "typeless_f1"),
        ("karakter maskeleme recall", res["char_recall"], "char_recall"),
        ("belge sızıntı oranı", res["doc_leak"], "doc_leak"),
    ]
    lines = [f"## {title}", "", "| metrik | değer | %95 GA |", "|---|---|---|"]
    lines += [f"| {name} | {v:.3f} | {c(k)} |" for name, v, k in rows]
    lines += ["", "| tür | P | R | F1 | destek |", "|---|---|---|---|---|"]
    for lab, v in sorted(res["per_label_exact"].items(), key=lambda kv: -(kv[1].tp + kv[1].fn)):
        lines.append(f"| {lab} | {v.precision:.2f} | {v.recall:.2f} | {v.f1:.2f} | {v.tp + v.fn} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", type=Path, required=True)
    ap.add_argument("--pred", type=Path, required=True)
    ap.add_argument("--drop", default="gecersiz", help="değerlendirmeden çıkarılacak özellikler")
    ap.add_argument("--labels", default="", help="yalnız bu türleri değerlendir, virgülle")
    a = ap.parse_args(argv)
    drop = tuple(x for x in a.drop.split(",") if x)
    gold, pred = load(a.gold), load(a.pred)
    title = f"{a.pred.name} — {a.gold.name} (çıkarılan: {', '.join(drop) or '-'})"
    if a.labels:
        keep = set(a.labels.split(","))
        gold = [{**g, "spans": [s for s in g["spans"] if s["label"] in keep]} for g in gold]
        pred = [{**p, "spans": [s for s in p["spans"] if s["label"] in keep]} for p in pred]
        title += f", türler: {a.labels}"
    res = evaluate(gold, pred, drop_attrs=drop)
    print(report(res, title))
    return 0


if __name__ == "__main__":
    sys.exit(main())
