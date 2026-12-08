"""Re-inflect a Turkish case suffix after substituting a new word (vowel harmony).

The LLM writes e.g. "{KISI_1}'e"; if KISI_1 becomes "Ayşe Kaya" the suffix must be
"'ya". Only the common case suffixes are handled; anything else is returned unchanged.
"""

from __future__ import annotations

import re

BACK = set("aıou")
FRONT = set("eiöü")
VOWELS = BACK | FRONT
VOICELESS = set("fstkçşhp")

_LOWER = str.maketrans("IİÇĞÖŞÜ", "ıiçğöşü")


def _low(s: str) -> str:
    return s.translate(_LOWER).lower()


def _last_vowel(word: str) -> str | None:
    for ch in reversed(_low(word)):
        if ch in VOWELS:
            return ch
    return None


def _a(v: str) -> str:
    return "a" if v in BACK else "e"


def _i(v: str) -> str:
    return {"a": "ı", "ı": "ı", "o": "u", "u": "u", "e": "i", "i": "i", "ö": "ü", "ü": "ü"}[v]


PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("dative", re.compile(r"^y?[ae]$")),
    ("accusative", re.compile(r"^y?[ıiuü]$")),
    ("genitive", re.compile(r"^n?[ıiuü]n$")),
    ("locative_ki", re.compile(r"^[dt][ae]ki$")),
    ("locative", re.compile(r"^[dt][ae]$")),
    ("ablative", re.compile(r"^[dt][ae]n$")),
    ("instrumental", re.compile(r"^y?l[ae]$")),
]


def harmonize(word: str, suffix: str) -> str:
    """`suffix` includes the leading apostrophe, e.g. "'den". Returns the corrected suffix."""
    if not suffix.startswith("'") or not word or not word[-1].isalpha():
        return suffix
    body = _low(suffix[1:])
    v = _last_vowel(word)
    if v is None:
        return suffix
    last = _low(word[-1])
    ends_vowel = last in VOWELS
    d = "t" if last in VOICELESS else "d"
    for kind, pat in PATTERNS:
        if not pat.match(body):
            continue
        if kind == "dative":
            out = ("y" if ends_vowel else "") + _a(v)
        elif kind == "accusative":
            out = ("y" if ends_vowel else "") + _i(v)
        elif kind == "genitive":
            out = ("n" if ends_vowel else "") + _i(v) + "n"
        elif kind == "locative":
            out = d + _a(v)
        elif kind == "locative_ki":
            out = d + _a(v) + "ki"
        elif kind == "ablative":
            out = d + _a(v) + "n"
        else:  # instrumental
            out = ("y" if ends_vowel else "") + "l" + _a(v)
        return "'" + out
    return suffix
