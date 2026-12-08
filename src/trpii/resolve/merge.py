"""Resolve overlapping candidate spans into a non-overlapping list."""

from __future__ import annotations

from trpii.types import Span

# Higher wins when two candidates overlap; then longer, then higher score.
PRIORITY = {
    "IBAN": 100, "KART": 90, "TCKN": 80, "VKN": 70, "EPOSTA": 65, "TELEFON": 60,
    "IP": 55, "PASAPORT": 50, "PLAKA": 45, "DOGUM_TARIHI": 40, "ADRES": 30,
    "OZEL": 95, "KURUM": 20, "KISI": 10,
}  # fmt: skip


def resolve(spans: list[Span]) -> list[Span]:
    ranked = sorted(
        spans,
        key=lambda s: (-PRIORITY.get(s.label, 0), -(s.end - s.start), -s.score, s.start),
    )
    taken: list[Span] = []
    for s in ranked:
        if all(s.end <= t.start or t.end <= s.start for t in taken):
            taken.append(s)
    return sorted(taken, key=lambda s: s.start)
