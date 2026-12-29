"""Undo what copying and typing do to a text, and remember where every character came from.

Text copied from web pages, PDF files or phones can hold characters that nobody sees: a soft
hyphen or a zero-width space inside a number, a no-break space, "ş" as "s" plus a mark. Rules and
the model would miss such values. ``clean`` gives a plain text for detection; ``original`` turns
offsets in it back into offsets of the text as it was.
"""

from __future__ import annotations

import re
import unicodedata

_UNSEEN = "\u00ad\u200b\u200c\u200d\u200e\u200f\u2060\ufeff"
_SPACES = "\t\u00a0\u1680\u2000-\u200a\u202f\u205f\u3000"
_ODD_RE = re.compile(rf"[{_UNSEEN}{_SPACES}\u0300-\u036f\uff01-\uff5e\u2010-\u2015\u2212]")


class Clean:
    def __init__(self, text: str) -> None:
        self.text = text
        self._places: list[tuple[int, int]] | None = None  # None: nothing was changed
        if _ODD_RE.search(text):
            self._build(text)

    def _build(self, text: str) -> None:
        chars: list[str] = []
        places: list[tuple[int, int]] = []
        for i, c in enumerate(text):
            if c in _UNSEEN:
                continue
            if chars and unicodedata.combining(c) and places[-1][1] == i:
                whole = unicodedata.normalize("NFC", chars[-1] + c)
                if len(whole) == 1:
                    chars[-1], places[-1] = whole, (places[-1][0], i + 1)
                    continue
            if re.match(rf"[{_SPACES}]", c):
                c = " "
            elif "\u2010" <= c <= "\u2015" or c == "\u2212":
                c = "-"
            elif "\uff01" <= c <= "\uff5e":
                c = unicodedata.normalize("NFKC", c)
            chars.append(c)
            places.append((i, i + 1))
        self.text, self._places = "".join(chars), places

    def original(self, start: int, end: int) -> tuple[int, int]:
        if self._places is None:
            return start, end
        return self._places[start][0], self._places[end - 1][1]
