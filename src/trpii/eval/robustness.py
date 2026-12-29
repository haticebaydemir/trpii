"""What still gets masked when the same texts are typed carelessly.

    python -m trpii.eval.robustness data/generated/dev_v3_clean.jsonl --model models/berturk-v4

Each row changes the texts in one way and keeps the annotation. An entity counts as masked when
every word of it is masked, whatever the label.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from trpii.eval.sensitivity import needless
from trpii.eval.speech import _words, judge, read_jsonl, recall
from trpii.pipeline import Detector, build_detector

Item = dict[str, Any]
Chars = list[tuple[str, int]]  # characters with their position in the original text, or -1

GROUPS = {"KISI": "kişi", "KURUM": "kurum", "ADRES": "adres"}  # the rest: numbers, e-mail
_NUMBERS = {"TELEFON", "TCKN", "VKN", "IBAN", "KART"}
_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
_LOWER = str.maketrans({"I": "ı", "İ": "i"})
_UPPER = str.maketrans({"i": "İ", "ı": "I"})
# The key next to a letter on a Turkish keyboard.
_KEYS = "as er ıu iş op uy üğ sa df rt tr nm mn lk kl yt bv hg zx şi cv gh"
_NEAR = {pair[0]: pair[1] for pair in _KEYS.split()}
_EMOJI = "😊🙏👍😅❤"


def _inside(item: Item, labels: set[str] | None = None) -> set[int]:
    return {
        i
        for s in item["spans"]
        if labels is None or s["label"] in labels
        for i in range(s["start"], s["end"])
    }


def _each(change: Callable[[str], str]) -> Callable[[Item, random.Random], Chars]:
    """A change that keeps the length of the text."""

    def run(item: Item, _: random.Random) -> Chars:
        text = change(item["text"])
        assert len(text) == len(item["text"])
        return [(c, i) for i, c in enumerate(text)]

    return run


def _no_punctuation(item: Item, _: random.Random) -> Chars:
    fixed = _inside(item, {s["label"] for s in item["spans"]} - set(GROUPS))
    return [(c, i) for i, c in enumerate(item["text"]) if i in fixed or c not in ".,;:!?'’\"“”"]


def _typos(item: Item, rng: random.Random) -> Chars:
    """About one word in six gets one wrong, missing, doubled or swapped letter."""
    fixed = _inside(item, {s["label"] for s in item["spans"]} - set(GROUPS))
    out: Chars = [(c, i) for i, c in enumerate(item["text"])]
    start = 0
    for word in item["text"].split(" "):
        end = start + len(word)
        if word.isalpha() and len(word) > 3 and start not in fixed and rng.random() < 1 / 6:
            i = rng.randrange(start + 1, end - 1)
            c = item["text"][i]
            kind = rng.choice(["wrong", "missing", "double", "swap"])
            if kind == "wrong":
                out[i] = (_NEAR.get(c.lower(), "e"), i)
            elif kind == "missing":
                out[i] = ("", i)
            elif kind == "double":
                out[i] = (c + c, i)
            else:
                out[i], out[i + 1] = (item["text"][i + 1], i), (c, i + 1)
        start = end + 1
    return out


def _number_format(item: Item, rng: random.Random) -> Chars:
    """Other separators between the digits: "0532-1234567", "100 000 001 46"."""
    text = item["text"]
    out: Chars = [(c, i) for i, c in enumerate(text)]
    for s in item["spans"]:
        if s["label"] not in _NUMBERS:
            continue
        separator, size = rng.choice([" ", "-", ".", "  ", " - "]), rng.choice([2, 3, 4])
        digits = 0
        for i in range(s["start"], s["end"]):
            if not text[i].isalnum():
                out[i] = ("", i)
                continue
            out[i] = ((separator if digits and digits % size == 0 else "") + text[i], i)
            digits += 1
    return out


def _emoji(item: Item, rng: random.Random) -> Chars:
    ends = {s["end"] - 1 for s in item["spans"] if rng.random() < 0.5}
    out: Chars = []
    for i, c in enumerate(item["text"]):
        out.append((c, i))
        if i in ends:
            out.append((rng.choice(_EMOJI), -1))
    return out


def _invisible(item: Item, rng: random.Random) -> Chars:
    """Characters that text copied from a web page or a PDF file carries along."""
    inside = _inside(item)
    out: Chars = []
    for i, c in enumerate(item["text"]):
        if c == " ":
            c = "\u00a0"
        elif i in inside and rng.random() < 0.2:
            c += rng.choice("\u200b\u00ad")
        out.append((c, i))
    return out


CHANGES: dict[str, Callable[[Item, random.Random], Chars]] = {
    "değişiklik yok": _each(lambda t: t),
    "küçük harf": _each(lambda t: t.translate(_LOWER).lower()),
    "BÜYÜK HARF": _each(lambda t: t.translate(_UPPER).upper()),
    "Türkçe karaktersiz": _each(lambda t: t.translate(_ASCII)),
    "küçük harf ve Türkçe karaktersiz": _each(
        lambda t: t.translate(_LOWER).lower().translate(_ASCII)
    ),
    "noktalama yok": _no_punctuation,
    "yazım hatası": _typos,
    "numarada farklı ayraç": _number_format,
    "bitişik emoji": _emoji,
    "görünmez karakter": _invisible,
}


def changed(item: Item, name: str) -> Item:
    """The item with its text changed and its spans moved along."""
    chars = CHANGES[name](item, random.Random(f"{name}-{item['id']}"))
    text, place = "", {}
    for piece, i in chars:
        if i >= 0:
            place[i] = (len(text), len(text) + len(piece))
        text += piece
    spans = []
    for s in item["spans"]:
        kept = [place[i] for i in range(s["start"], s["end"]) if i in place]
        kept = [(a, b) for a, b in kept if a < b]
        if kept:
            spans.append({**s, "start": min(kept)[0], "end": max(b for _, b in kept)})
    return {**item, "text": text, "spans": spans}


def outcomes(detector: Detector, item: Item) -> list[tuple[Item, str]]:
    """Every annotated value, and whether it was masked: "tam", "kısmi" or "kaçan"."""
    masked = [False] * len(item["text"])
    for found in detector(item["text"]):
        masked[found.start : found.end] = [True] * (found.end - found.start)
    out = []
    for s in item["spans"]:
        if "gecersiz" not in (s.get("attrs") or {}):
            words = _words(item["text"][s["start"] : s["end"]])
            places = [(s["start"] + w.start, s["start"] + w.end) for w in words]
            out.append((s, judge(places, masked)))
    return out


def row(detector: Detector, items: list[Item]) -> list[str]:
    counts: dict[str, Counter[str]] = {g: Counter() for g in [*GROUPS.values(), "numara"]}
    leaks = documents = 0
    for item in items:
        results = outcomes(detector, item)
        for s, outcome in results:
            counts[GROUPS.get(s["label"], "numara")][outcome] += 1
        documents += bool(results)
        leaks += any(outcome != "tam" for _, outcome in results)
    total: Counter[str] = sum(counts.values(), Counter())
    rates = [recall(total), *(recall(c) for c in counts.values()), leaks / max(1, documents)]
    return [f"{x:.3f}" for x in rates] + [f"{needless(detector, items):.1f}"]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m trpii.eval.robustness")
    ap.add_argument("gold", type=Path)
    ap.add_argument("--model")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--problems", type=Path, help="kaçanları JSONL olarak yaz")
    a = ap.parse_args(argv)
    gold = read_jsonl(a.gold)
    detector = build_detector(a.model)
    lines = [
        "| yazım | tam maskelenen | " + " | ".join(GROUPS.values()) + " | numara, e-posta "
        "| belge sızıntı oranı ↓ | gereksiz ↓ |",
        "|---|" + "---|" * 7,
    ]
    print("\n".join(lines), flush=True)
    problems = []
    for name in CHANGES:
        items = [changed(item, name) for item in gold]
        lines.append(f"| {name} | " + " | ".join(row(detector, items)) + " |")
        print(lines[-1], flush=True)
        for item in items if a.problems else ():
            for s, outcome in outcomes(detector, item):
                if outcome != "tam":
                    value = item["text"][s["start"] : s["end"]]
                    problems.append(
                        {"change": name, "label": s["label"], "value": value, "text": item["text"]}
                    )
    if a.out:
        a.out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    if a.problems:
        body = "\n".join(json.dumps(p, ensure_ascii=False) for p in problems)
        a.problems.write_text(body + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
