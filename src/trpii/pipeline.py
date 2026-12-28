"""Put the detection layers together: rules, spoken numbers, model, dictionary."""

from __future__ import annotations

from collections.abc import Callable

from trpii.detect import detect
from trpii.detect.lexicon import drop_suffixed, known_orgs
from trpii.detect.rules.spoken import spoken
from trpii.resolve.merge import resolve
from trpii.types import Span

Detector = Callable[[str], list[Span]]


def build_detector(model_path: str | None = None, *, lexicon: bool = True) -> Detector:
    """Rules, plus the fine-tuned model when a path is given, plus known organisations.

    Where a model span and a dictionary span overlap, the longer one wins, unless the extra
    part is only a suffix.
    """
    model: Detector | None = None
    if model_path is not None:
        from trpii.model.infer import ModelDetector

        model = ModelDetector(model_path).detect

    def run(text: str) -> list[Span]:
        spans = detect(text) + spoken(text)
        known = known_orgs(text) if lexicon else []
        if model is not None:
            spans += drop_suffixed(text, model(text), known)
        return resolve(spans + known)

    return run
