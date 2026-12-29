"""Resolve overlapping candidate spans into a non-overlapping list."""

from __future__ import annotations

from bisect import bisect_left, bisect_right

from trpii.types import Span

# Higher wins when two candidates overlap; then longer, then higher score.
PRIORITY = {
    "IBAN": 100, "KART": 90, "TCKN": 80, "VKN": 70, "EPOSTA": 65, "TELEFON": 60,
    "IP": 55, "PASAPORT": 50, "PLAKA": 45, "DOGUM_TARIHI": 40, "ADRES": 30,
    "OZEL": 95, "KURUM": 20, "KISI": 10,
}  # fmt: skip


# Found by the model, so they may reach into a number or another name.
_CUT = {"KISI", "KURUM", "ADRES"}


def _rest(s: Span, taken: list[Span], text: str) -> list[Span]:
    """The parts of ``s`` outside the spans that beat it: they are personal too."""
    out, start = [], s.start
    for end, following in [*((t.start, t.end) for t in taken), (s.end, s.end)]:
        inside = [i for i in range(start, end) if text[i].isalnum()]
        if inside:
            out.append(Span(inside[0], inside[-1] + 1, s.label, s.score, s.source))
        start = max(start, following)
    return out


def resolve(spans: list[Span], text: str | None = None) -> list[Span]:
    """With ``text``, a name or an address that overlaps a stronger span keeps its other part:
    "Ahmet [Yılmaz Holding]" gives KISI and KURUM. Without it, the weaker span is dropped."""
    ranked = sorted(
        spans,
        key=lambda s: (-PRIORITY.get(s.label, 0), -(s.end - s.start), -s.score, s.start),
    )
    taken: list[Span] = []  # ordered, without overlaps
    starts: list[int] = []
    for s in ranked:
        first = bisect_right(starts, s.start)
        first -= first > 0 and taken[first - 1].end > s.start
        beaten_by = taken[first : bisect_left(starts, s.end)]
        if not beaten_by:
            parts = [s]
        else:
            parts = _rest(s, beaten_by, text) if text is not None and s.label in _CUT else []
        for part in parts:
            i = bisect_left(starts, part.start)
            taken.insert(i, part)
            starts.insert(i, part.start)
    return taken
