"""Put the detection layers together: rules, model, dictionary."""

from __future__ import annotations

from collections.abc import Callable
from threading import Lock
from typing import TYPE_CHECKING

from trpii.detect import detect
from trpii.detect.lexicon import drop_suffixed, known_orgs
from trpii.detect.rules.spoken import spoken
from trpii.detect.rules.transcript import transcript, whole_company_names
from trpii.resolve.merge import resolve
from trpii.types import Span

if TYPE_CHECKING:
    from trpii.model.infer import SpanModel

Detector = Callable[[str], list[Span]]


def build_detector(
    model_path: str | SpanModel | None = None, *, lexicon: bool = True, speech: bool = False
) -> Detector:
    """Rules, plus the fine-tuned model when a path is given, plus known organisations.

    Where a model span and a dictionary span overlap, the longer one wins, unless the extra
    part is only a suffix.

    speech: the text comes from speech recognition. Adds rules for numbers and e-mail
    addresses the way Whisper writes them; they would raise false alarms in typed text.
    """
    model: Detector | None = None
    one_at_a_time = Lock()  # the tokenizer cannot be used by two threads at once
    if model_path is not None:
        from trpii.model.infer import load_model

        loaded = load_model(model_path) if isinstance(model_path, str) else model_path
        model = loaded.detect

    def run(text: str) -> list[Span]:
        spans = detect(text) + spoken(text) + (transcript(text) if speech else [])
        known = known_orgs(text) if lexicon else []
        if model is not None:
            with one_at_a_time:
                found = model(text)
            spans += drop_suffixed(text, found, known)
        spans += known
        return resolve(whole_company_names(text, spans) if speech else spans)

    return run
