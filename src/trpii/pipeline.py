"""Put the detection layers together: rules, model, dictionary."""

from __future__ import annotations

from collections.abc import Callable
from threading import Lock
from typing import TYPE_CHECKING

from trpii.detect import detect
from trpii.detect.lexicon import drop_suffixed, known_orgs
from trpii.detect.rules.context import announced
from trpii.detect.rules.spoken import spoken
from trpii.detect.rules.transcript import transcript, whole_company_names
from trpii.normalize.clean import Clean
from trpii.resolve.merge import resolve
from trpii.types import Span

if TYPE_CHECKING:
    from trpii.model.infer import SpanModel

Detector = Callable[[str], list[Span]]

# Chosen on development data (python -m trpii.eval.sensitivity): over three training seeds,
# documents with a leak fell from 3.3% to 1.5%, for one more needlessly masked word in 1000.
THRESHOLD = 0.05


_LOWER = str.maketrans({"I": "ı", "İ": "i"})


def _calm(text: str) -> str:
    """A text written all in capitals, in small letters. The model saw few such texts: it takes
    many ordinary words in capitals for names. The rules do not look at the case."""
    letters = [c for c in text if c.isupper() or c.islower()]
    if len(text.split()) < 3 or sum(c.isupper() for c in letters) < 0.8 * len(letters):
        return text
    lower = text.translate(_LOWER).lower()
    return lower if len(lower) == len(text) else text


def build_detector(
    model_path: str | SpanModel | None = None,
    *,
    lexicon: bool = True,
    speech: bool = False,
    threshold: float | None = THRESHOLD,
) -> Detector:
    """Rules, plus the fine-tuned model when a path is given, plus known organisations.

    Where a model span and a dictionary span overlap, the longer one wins, unless the extra
    part is only a suffix.

    threshold: a word is masked when the model gives personal labels at least this probability.
    Lower values leak less and mask more words that are not personal. With None, a word is
    masked only when a personal label is the most likely one.

    speech: the text comes from speech recognition. Adds rules for numbers and e-mail
    addresses the way Whisper writes them; they would raise false alarms in typed text.
    """
    model: Detector | None = None
    one_at_a_time = Lock()  # the tokenizer cannot be used by two threads at once
    if model_path is not None:
        from trpii.model.infer import load_model

        loaded = load_model(model_path, threshold) if isinstance(model_path, str) else model_path
        model = loaded.detect

    def run(raw: str) -> list[Span]:
        clean = Clean(raw)
        return [
            Span(*clean.original(s.start, s.end), s.label, s.score, s.source)
            for s in find(clean.text)
        ]

    def find(text: str) -> list[Span]:
        spans = detect(text) + announced(text) + spoken(text)
        spans += transcript(text) if speech else []
        known = known_orgs(text) if lexicon else []
        if model is not None:
            with one_at_a_time:
                found = model(_calm(text))
            spans += drop_suffixed(text, found, known)
        spans += known
        return resolve(whole_company_names(text, spans) if speech else spans, text)

    return run
