"""Core data types shared by every module."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

LABELS = (
    "KISI", "KURUM", "ADRES", "TCKN", "VKN", "IBAN", "KART", "TELEFON",
    "EPOSTA", "PLAKA", "IP", "DOGUM_TARIHI", "PASAPORT", "OZEL",
)  # fmt: skip


@dataclass(frozen=True)
class Span:
    """A detected entity. Offsets are Python character indices into the ORIGINAL text."""

    start: int
    end: int
    label: str
    score: float
    source: str  # "rules" | "model" | "lexicon"
    group: int | None = None  # coreference cluster id

    def __post_init__(self) -> None:
        if not 0 <= self.start < self.end:
            raise ValueError(f"invalid span offsets: {self.start}..{self.end}")
        if not 0.0 <= self.score <= 1.0:
            raise ValueError(f"score out of range: {self.score}")


def check_list(name: str, given: object) -> None:
    """labels="TELEFON" would be read as seven one-letter labels, and nothing would be masked."""
    if isinstance(given, str):
        raise TypeError(f"{name} must be a list, not one text")


def check_labels(labels: Iterable[str]) -> None:
    """A mistyped label must not end in personal data being sent out unmasked."""
    if unknown := sorted(set(labels) - set(LABELS)):
        raise ValueError(f"unknown labels: {', '.join(unknown)}. Known: {', '.join(LABELS)}")
