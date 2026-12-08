"""Core data types shared by every module."""

from __future__ import annotations

from dataclasses import dataclass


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
