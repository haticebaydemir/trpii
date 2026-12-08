"""Character spans <-> BIO token labels. Pure Python: no torch needed, fully unit-tested.

A token belongs to a span when its character range overlaps it. The first token of
a span gets B-, the rest I-. Special tokens (empty offsets) get -100 and are ignored
by the loss.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

LABELS = (
    "KISI", "KURUM", "ADRES", "TCKN", "VKN", "IBAN", "KART", "TELEFON",
    "EPOSTA", "PLAKA", "IP", "DOGUM_TARIHI", "PASAPORT", "OZEL",
)  # fmt: skip
TAGS = ("O", *(f"{p}-{lab}" for lab in LABELS for p in ("B", "I")))
TAG2ID = {t: i for i, t in enumerate(TAGS)}
IGNORE = -100


def tags_for(offsets: Sequence[tuple[int, int]], spans: Sequence[dict[str, Any]]) -> list[int]:
    """Tag ids for one tokenized window. `offsets` are (start, end) char offsets."""
    ordered = sorted(spans, key=lambda s: s["start"])
    out: list[int] = []
    prev_span = -1
    for a, b in offsets:
        if a == b:
            out.append(IGNORE)
            continue
        hit = -1
        for k, s in enumerate(ordered):
            if a < s["end"] and s["start"] < b:
                hit = k
                break
        if hit < 0:
            out.append(TAG2ID["O"])
            prev_span = -1
            continue
        lab = ordered[hit]["label"]
        if lab not in LABELS:
            out.append(TAG2ID["O"])
            prev_span = -1
            continue
        out.append(TAG2ID[("I-" if hit == prev_span else "B-") + lab])
        prev_span = hit
    return out


def spans_from_tags(
    offsets: Sequence[tuple[int, int]],
    tag_ids: Sequence[int],
    probs: Sequence[float] | None = None,
) -> list[dict[str, Any]]:
    """Merge token tags back into character spans. An I- without a matching open span
    starts a new one (lenient decoding). Score is the mean token probability."""
    spans: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    scores: list[float] = []

    def close() -> None:
        nonlocal cur, scores
        if cur is not None:
            cur["score"] = sum(scores) / len(scores) if scores else 1.0
            spans.append(cur)
        cur, scores = None, []

    for i, ((a, b), t) in enumerate(zip(offsets, tag_ids, strict=True)):
        if a == b or t < 0:
            continue
        tag = TAGS[t]
        if tag == "O":
            close()
            continue
        prefix, lab = tag.split("-", 1)
        if prefix == "B" or cur is None or cur["label"] != lab:
            close()
            cur = {"start": a, "end": b, "label": lab}
        else:
            cur["end"] = b
        if probs is not None:
            scores.append(float(probs[i]))
    close()
    return spans


def trim(text: str, spans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Drop surrounding whitespace and trailing punctuation the tokenizer pulled in."""
    out = []
    for s in spans:
        a, b = s["start"], s["end"]
        while a < b and text[a].isspace():
            a += 1
        while b > a and (text[b - 1].isspace() or text[b - 1] in ",;:"):
            b -= 1
        if a < b:
            out.append({**s, "start": a, "end": b})
    return out
