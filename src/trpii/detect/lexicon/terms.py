"""The user's own words to mask: project names, product codes, customer names."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable

from trpii.normalize.fold import SUFFIX, fold
from trpii.types import Span


def term_finder(terms: Iterable[str]) -> Callable[[str], list[Span]]:
    """A detector for these terms, in any letter case and with or without Turkish letters."""
    words = sorted({" ".join(fold(t).split()) for t in terms} - {""}, key=len, reverse=True)
    if not words:
        return lambda text: []
    names = "|".join(re.escape(w).replace(r"\ ", r"\s+") for w in words)
    pattern = re.compile(rf"(?<!\w)({names})(?={SUFFIX}?(?!\w))")
    return lambda text: [
        Span(m.start(1), m.end(1), "OZEL", 1.0, "lexicon") for m in pattern.finditer(fold(text))
    ]
