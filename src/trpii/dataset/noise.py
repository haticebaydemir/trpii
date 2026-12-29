"""Careless spelling for a part of the training texts.

``trpii.eval.robustness`` measures how trpii copes with careless texts. The mistakes here are
made in another way on purpose (typical Turkish short forms, a vowel left out, words run
together, only some letters without their marks): with the same code, the test would only show
that the model learned the test's own mistakes.
"""

from __future__ import annotations

import random
import re
from collections.abc import Callable
from typing import Any

Record = dict[str, Any]
Edit = tuple[int, int, str]  # replace text[start:end]

NAMES = {"KISI", "KURUM", "ADRES"}
_VOWELS = "aeıioöuü"
_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
_LOWER = str.maketrans("Iİ", "ıi")
_UPPER = str.maketrans("ıi", "Iİ")
_SHORT = {
    "bir": "bi", "değil": "deil", "geliyorum": "geliyom", "tamam": "tmm", "merhaba": "mrb",
    "teşekkürler": "tşkler", "teşekkür": "tşk", "nasıl": "nasl", "şey": "şy", "lütfen": "ltfn",
    "sonra": "sora", "yapıyorum": "yapıyom", "istiyorum": "istiyom", "kadar": "kdr", "için": "içn",
    "çünkü": "çünki", "herhalde": "heralde", "yalnız": "yanlız", "selam": "slm",
}  # fmt: skip


def upper(text: str) -> str:
    return text.translate(_UPPER).upper()


def lower(text: str) -> str:
    return text.translate(_LOWER).lower()


def edit(record: Record, edits: list[Edit]) -> Record:
    """Apply edits that do not cross the border of a span, and move the spans along."""
    text = record["text"]
    out, moved, pos = "", {}, 0
    marks = sorted({x for s in record["spans"] for x in (s["start"], s["end"])})
    for start, end, new in [*sorted(edits), (len(text), len(text), "")]:
        while marks and marks[0] <= start:
            moved[marks[0]] = len(out) + marks[0] - pos
            del marks[0]
        out += text[pos:start]
        # a border inside or at the end of the edit
        while marks and marks[0] <= end:
            moved[marks[0]] = len(out) + len(new)
            del marks[0]
        out += new
        pos = end
    spans = [{**s, "start": moved[s["start"]], "end": moved[s["end"]]} for s in record["spans"]]
    return {**record, "text": out, "spans": spans}


def _words(record: Record) -> list[tuple[int, int, bool]]:
    """(start, end, is a name) of the words that may be changed: numbers and e-mails may not."""
    out = []
    for m in re.finditer(r"[^\W\d_]+", record["text"]):
        inside = [s for s in record["spans"] if s["start"] < m.end() and m.start() < s["end"]]
        if all(s["label"] in NAMES and s["start"] <= m.start() for s in inside) and all(
            m.end() <= s["end"] for s in inside
        ):
            out.append((m.start(), m.end(), bool(inside)))
    return out


def _misspell(word: str, rng: random.Random) -> str:
    if lower(word) in _SHORT:
        return _SHORT[lower(word)]
    inner = [i for i in range(1, len(word) - 1) if word[i] in _VOWELS]
    kind = rng.choice(["vowel", "marks", "marks", "end"])
    if kind == "vowel" and inner:
        i = rng.choice(inner)
        return word[:i] + word[i + 1 :]
    if kind == "end" and word[-1] in _VOWELS:
        return word + word[-1] * rng.randint(1, 3)
    marked = [i for i, c in enumerate(word) if c.translate(_ASCII) != c]
    if marked:
        i = rng.choice(marked)
        return word[:i] + word[i].translate(_ASCII) + word[i + 1 :]
    return word


def careless(record: Record, rng: random.Random) -> Record:
    edits = []
    for a, b, _ in _words(record):
        if b - a > 2 and rng.random() < 1 / 7:
            edits.append((a, b, _misspell(record["text"][a:b], rng)))
    record = edit(record, edits)
    # run together: "bugün geldim" -> "bugüngeldim", never next to a value
    borders = {x for s in record["spans"] for x in (s["start"], s["end"])}
    gaps = [
        m
        for m in re.finditer(r"(?<=[a-zçğıöşü]) (?=[a-zçğıöşü])", record["text"])
        if not borders & {m.start(), m.end()}
        and not any(s["start"] < m.start() < s["end"] for s in record["spans"])
    ]
    return edit(record, [(m.start(), m.end(), "") for m in gaps if rng.random() < 0.04])


def some_marks_missing(record: Record, rng: random.Random) -> Record:
    text = record["text"]
    return edit(
        record,
        [(a, b, text[a:b].translate(_ASCII)) for a, b, _ in _words(record) if rng.random() < 0.6],
    )


def small_letters(record: Record, rng: random.Random) -> Record:
    text = record["text"]
    return edit(record, [(a, b, lower(text[a:b])) for a, b, _ in _words(record)])


def small_names(record: Record, rng: random.Random) -> Record:
    text = record["text"]
    return edit(record, [(a, b, lower(text[a:b])) for a, b, name in _words(record) if name])


def capital_names(record: Record, rng: random.Random) -> Record:
    text = record["text"]
    return edit(record, [(a, b, upper(text[a:b])) for a, b, name in _words(record) if name])


def capital_sentence(record: Record, rng: random.Random) -> Record:
    """One sentence in capitals; most of these words are not names."""
    text = record["text"]
    sentences = [m.span() for m in re.finditer(r"[^.!?]+[.!?]*", text)]
    a, b = rng.choice(sentences)
    return edit(
        record, [(x, y, upper(text[x:y])) for x, y, _ in _words(record) if a <= x and y <= b]
    )


def no_apostrophe(record: Record, rng: random.Random) -> Record:
    """ "Ahmet'e" -> "Ahmete": the annotation still ends before the suffix."""
    ends = {s["end"] for s in record["spans"] if s["label"] in NAMES}
    text = record["text"]
    return edit(record, [(e, e + 1, "") for e in ends if text[e : e + 1] in ("'", "’")])


CHANGES: list[Callable[[Record, random.Random], Record]] = [
    careless,
    careless,
    some_marks_missing,
    small_letters,
    small_names,
    capital_names,
    capital_sentence,
    no_apostrophe,
]


def add_noise(record: Record, rng: random.Random) -> Record:
    change = rng.choice(CHANGES)
    out = change(record, rng)
    if out["text"] == record["text"]:  # nothing to change, for example no name in the text
        change = careless
        out = change(record, rng)
    return {**out, "meta": {**record.get("meta", {}), "noise": change.__name__}}
