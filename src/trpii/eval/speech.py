"""Measure detection on speech-recognition output.

    reviewed text -> spoken text -> synthetic voice -> speech recognition -> trpii

The middle two steps need extra packages and run in scripts/speech_run.py.

    python -m trpii.eval.speech prepare data/generated/dev_v3_clean.jsonl data/speech/dev
    python -m trpii.eval.speech score data/speech/dev --model models/berturk-v4

An entity counts as found when every word the recogniser wrote for it is masked. Whether the
recogniser heard the right digits does not matter here: a wrong digit still points to a person.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, NamedTuple

from trpii.detect.rules.spoken import _WORDS
from trpii.eval.verbalize import verbalize
from trpii.normalize.fold import fold
from trpii.pipeline import Detector, build_detector

VOICES = ["normal", "tiz", "kalın"]  # one voice at three pitches, see scripts/speech_run.py
OUTCOMES = ["tam", "kısmi", "kaçan", "yazılmamış"]
Item = dict[str, Any]


def read_jsonl(path: Path) -> list[Item]:
    lines = path.read_text(encoding="utf-8").split("\n")
    return [json.loads(line) for line in lines if line.strip()]


# --------------------------------------------------------------------- prepare


def _suitable(rec: Item) -> bool:
    """Skip texts typed without Turkish letters (they would be mispronounced) and broken values."""
    if any(a in ("gecersiz", "kismi") for s in rec["spans"] for a in s.get("attrs") or {}):
        return False
    return len(rec["text"]) < 40 or bool(re.search("[çğışöüÇĞİŞÖÜ]", rec["text"]))


def prepare(source: Path, folder: Path, seed: int = 0) -> int:
    items: list[Item] = []
    for rec in filter(_suitable, read_jsonl(source)):
        rng = random.Random(f"{seed}-{rec['id']}")
        text, spans = verbalize(rec["text"], rec["spans"], rng)
        i = len(items)
        items.append(
            {
                "id": rec["id"],
                "text": text,
                "spans": spans,
                "voice": VOICES[i % len(VOICES)],
                "line": "telefon" if i // len(VOICES) % 2 else "temiz",
            }
        )
    folder.mkdir(parents=True, exist_ok=True)
    body = "\n".join(json.dumps(x, ensure_ascii=False) for x in items) + "\n"
    (folder / "items.jsonl").write_text(body, encoding="utf-8")
    return len(items)


# ----------------------------------------------------------------------- align

_NUMBER_RE = re.compile(rf"(?:{'|'.join(_WORDS)}|\d+)+")
_DIGITS_RE = re.compile(r"\d{4}")
_GAP_COST = 0.55


class _Word(NamedTuple):
    key: str
    start: int
    end: int


def _words(text: str) -> list[_Word]:
    folded = fold(text)
    out = []
    for m in re.finditer(r"\S+", folded):
        core = re.search(r"\w(?:.*\w)?", m.group().split("'")[0].split("’")[0])
        if core:
            out.append(_Word(core.group(), m.start() + core.start(), m.start() + core.end()))
    return out


def _is_number(word: str) -> bool:
    return bool(_NUMBER_RE.fullmatch(re.sub(r"\W", "", word)))


def _similar(a: str, b: str) -> float:
    if a == b:
        return 1.0
    if _is_number(a) and _is_number(b):
        return 0.9
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def _align(ref: list[_Word], hyp: list[_Word]) -> list[int | None]:
    """For every reference word, the recognised word it corresponds to."""
    n, m = len(ref), len(hyp)
    cost = [[(i + j) * _GAP_COST for j in range(m + 1)] for i in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost[i][j] = min(
                cost[i - 1][j - 1] + 1.2 * (1 - _similar(ref[i - 1].key, hyp[j - 1].key)),
                cost[i - 1][j] + _GAP_COST,
                cost[i][j - 1] + _GAP_COST,
            )
    out: list[int | None] = [None] * n
    i, j = n, m
    while i and j:
        match = 1.2 * (1 - _similar(ref[i - 1].key, hyp[j - 1].key))
        if abs(cost[i][j] - cost[i - 1][j - 1] - match) < 1e-9:
            i, j = i - 1, j - 1
            out[i] = j
        elif abs(cost[i][j] - cost[i - 1][j] - _GAP_COST) < 1e-9:
            i -= 1
        else:
            j -= 1
    return out


def locate(item: Item, transcript: str) -> list[list[tuple[int, int]]]:
    """For every entity of the item, where its words are in the transcript."""
    ref, hyp = _words(item["text"]), _words(transcript)
    pairs = [
        # "tc" matched to a glued "TC35609767092" must not hide the number from its own entity
        None if p is not None and _DIGITS_RE.search(hyp[p].key) and not _is_number(w.key) else p
        for w, p in zip(ref, _align(ref, hyp), strict=True)
    ]
    out = []
    for s in item["spans"]:
        inside = [i for i, w in enumerate(ref) if w.start < s["end"] and s["start"] < w.end]
        hits = {p for i in inside if (p := pairs[i]) is not None}
        if inside:
            before = [p for p in pairs[: inside[0]] if p is not None]
            after = [p for p in pairs[inside[-1] + 1 :] if p is not None]
            low, high = max(before, default=-1), min(after, default=len(hyp))
            # Extra words between two parts of the entity, and extra digits at its edges.
            hits |= {
                j
                for j in range(low + 1, high)
                if (hits and min(hits) < j < max(hits))
                or (any(c.isdigit() for c in hyp[j].key) and s["label"] not in ("KISI", "KURUM"))
            }
        if s["label"] in ("TELEFON", "TCKN", "VKN", "KART"):
            hits = {j for j in hits if _is_number(hyp[j].key) or _DIGITS_RE.search(hyp[j].key)}
        out.append([(hyp[j].start, hyp[j].end) for j in sorted(hits)])
    return out


# ----------------------------------------------------------------------- score


def judge(words: list[tuple[int, int]], masked: list[bool]) -> str:
    if not words:
        return "yazılmamış"
    found = sum(sum(masked[a:b]) * 2 >= b - a for a, b in words)
    return "tam" if found == len(words) else "kısmi" if found else "kaçan"


def score(items: list[Item], heard: dict[str, str], detector: Detector) -> dict[str, Any]:
    counts: dict[str, Counter[str]] = {}
    lines: dict[str, Counter[str]] = {}
    docs: list[Counter[str]] = []
    problems: list[str] = []
    false_alarms = 0
    for item in items:
        text = heard[item["id"]]
        spans = detector(text)
        masked = [False] * len(text)
        for s in spans:
            masked[s.start : s.end] = [True] * (s.end - s.start)
        places = locate(item, text)
        doc: Counter[str] = Counter()
        for gold, words in zip(item["spans"], places, strict=True):
            outcome = judge(words, masked)
            doc[outcome] += 1
            counts.setdefault(gold["label"], Counter())[outcome] += 1
            lines.setdefault(item["line"], Counter())[outcome] += 1
            if outcome != "tam":
                said = item["text"][gold["start"] : gold["end"]]
                wrote = text[words[0][0] : words[-1][1]] if words else "-"
                problems.append(
                    f"- {outcome} {gold['label']} | söylenen: {said} | yazılan: {wrote}"
                )
        everything = [w for words in places for w in words]
        for s in spans:
            if all(s.end <= a or b <= s.start for a, b in everything):
                false_alarms += 1
                problems.append(f"- fazladan {s.label} | {text[s.start : s.end]} | {text}")
        docs.append(doc)
    return {
        "counts": counts, "lines": lines, "docs": docs, "problems": problems,
        "false_alarms": false_alarms, "n": len(items),
    }  # fmt: skip


def recall(c: Counter[str]) -> float:
    written = c["tam"] + c["kısmi"] + c["kaçan"]
    return c["tam"] / written if written else 0.0


def interval(docs: list[Counter[str]], rounds: int = 1000) -> tuple[float, float]:
    rng = random.Random(0)
    values = sorted(recall(sum((rng.choice(docs) for _ in docs), Counter())) for _ in range(rounds))
    return values[int(0.025 * rounds)], values[int(0.975 * rounds) - 1]


def report(title: str, res: dict[str, Any]) -> str:
    total: Counter[str] = sum(res["counts"].values(), Counter())
    low, high = interval(res["docs"])
    out = [
        f"## {title}: {res['n']} kayıt",
        "",
        f"tam yakalama: {recall(total):.3f} [{low:.3f}, {high:.3f}] · "
        f"fazladan işaret: {res['false_alarms']}",
        " · ".join(f"{name}: {recall(c):.3f}" for name, c in sorted(res["lines"].items())),
        "",
        "| tür | tam yakalama | " + " | ".join(OUTCOMES) + " |",
        "|---|---|" + "---|" * len(OUTCOMES),
    ]
    for label, c in sorted(res["counts"].items(), key=lambda kv: -kv[1].total()):
        cells = " | ".join(str(c[o]) for o in OUTCOMES)
        out.append(f"| {label} | {recall(c):.2f} | {cells} |")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m trpii.eval.speech")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare", help="okunacak metinleri hazırla")
    p.add_argument("source", type=Path)
    p.add_argument("folder", type=Path)
    s = sub.add_parser("score", help="tanınan konuşmada ölç")
    s.add_argument("folder", type=Path)
    s.add_argument("--model")
    a = ap.parse_args(argv)
    if a.command == "prepare":
        print(f"{prepare(a.source, a.folder)} kayıt hazırlandı: {a.folder / 'items.jsonl'}")
        return 0

    heard = {x["id"]: x["text"] for x in read_jsonl(a.folder / "transcripts.jsonl")}
    everything = read_jsonl(a.folder / "items.jsonl")
    items = [x for x in everything if x["id"] in heard]
    if len(items) < len(everything):
        print(f"not: {len(everything) - len(items)} kaydın yazısı henüz yok", file=sys.stderr)
    problems = []
    for title, speech in (("yazı modu", False), ("konuşma modu", True)):
        res = score(items, heard, build_detector(a.model, speech=speech))
        print(report(title, res))
        problems = res["problems"]
    path = a.folder / "problems.md"
    path.write_text("\n".join(problems) + "\n", encoding="utf-8")
    print(f"kaçanlar: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
