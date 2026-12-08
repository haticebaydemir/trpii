"""Detection entry point."""

from __future__ import annotations

from trpii.detect.rules.detectors import DETECTORS
from trpii.resolve.merge import resolve
from trpii.types import Span


def detect(text: str) -> list[Span]:
    """All rule-based detections, overlaps resolved. Offsets index the input string."""
    cands = [s for fn in DETECTORS.values() for s in fn(text)]
    return resolve(cands)
