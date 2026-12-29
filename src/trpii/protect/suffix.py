"""Make a Turkish suffix fit the value that a placeholder is replaced with.

A language model writes "[KISI_1]'a" without knowing the name, so plain replacement gives
"Ayşe'a". The suffix is recognised (here the dative) and written again for the real value:
"Ayşe'ye", "Ahmet'e", "SGK'ya", "0532 123 45 67'ye", "Sağlık Bakanlığı'na".

Suffixes are templates. Capital letters change with the word they follow:

    A  a e            I  ı i u ü          D  d t            C  c ç
    Y  y after a vowel                    N  n after a vowel
    X  n after a compound that ends in a possessive ("Bakanlığı")
    ?  X if it applies, otherwise Y
"""

from __future__ import annotations

import re
from functools import cache
from typing import NamedTuple

TEMPLATES = [
    "?A", "?I", "NIn", "XDA", "XDAn", "YlA", "CA", "XDAki", "NInki", "lI", "lIk", "sIz",
    "lAr", "lArA", "lArI", "lArIn", "lArDA", "lArDAn", "lArlA",
    "DIr", "YDI", "YmIş", "YsA", "YIm", "XDAydI", "XDAymIş", "XDAdIr", "XDAkilAr",
]  # fmt: skip
_BACK, _VOWELS = "aıou", "aeıioöuü"
_HIGH = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}
_PLAIN = str.maketrans("âîû", "aiu")


def _lower(text: str) -> str:
    return text.replace("I", "ı").replace("İ", "i").lower().translate(_PLAIN)


class Ending(NamedTuple):
    """What a suffix needs to know about the word before it."""

    vowel: str  # the last vowel
    last: str  # the last sound
    possessive: bool = False


# ---------------------------------------------------------------- how a value ends

_DIGITS = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
# Words whose last "a", "o" or "u" is followed by a soft l or t: "Kemal'e", "Petrol'ü".
_SOFT_RE = re.compile(
    r"(?:kemal|cemal|celal|hilal|bilal|nihal|zuhal|iclal|ikbal|meral|seyyal|neval|istiklal|"
    r"resul|kabul|nebahat|seyahat|ziraat|istikbal|metal|medikal|terminal|festival|global|"
    r"dijital|dental|final|sosyal|petrol|kontrol)\Z"
)
_POSSESSIVE_RE = re.compile(
    r"(?:s[ıiuü]|ğ[ıiuü]|l[ae]r[ıi]|merkezi|şirketi|kurumu|kurulu|vakfı|okulu|ofisi|ajansı|evi|"
    r"servisi|kulübü|meclisi|sistemi|platformu|parkı|hattı|holdingi|marketi|oteli|koleji|kreşi|kooperatifi|laboratuvarı|yönetimi|"
    r"fonu|salonu|restoranı|kuaförü|apartmanı|bloku|bulvarı|meydanı|limanı|sahili|köyü|mektebi|"
    r"terminali|festivali)\Z"
)


def _spoken_number(digits: str) -> str:
    if not digits.endswith("0") or len(digits) == 1:
        return _DIGITS[int(digits[-1])]
    if digits[-2] != "0":
        return _TENS[int(digits[-2])]
    if len(digits) in (3, 4) and digits.strip("0"):
        return "bin" if digits.endswith("000") else "yüz"
    return "sıfır"


def ending_of(value: str, label: str) -> Ending | None:
    """How the value sounds at its end; None when it has no letter or digit."""
    parts = re.findall(r"[^\W\d_]+|\d+", value)
    if not parts:
        return None
    word = parts[-1]
    if word.isdigit():
        spoken = _spoken_number(word)
        return Ending(_last_vowel(spoken), spoken[-1])
    folded = _lower(word)
    initials = label == "KURUM" and word.isupper() and len(word) <= 5
    if not _last_vowel(folded) or (initials and not _last_vowel(folded[-2:])):
        vowel = "a" if folded[-1] == "k" else "e"  # read letter by letter: "se-ge-ka"
        return Ending(vowel, vowel)
    if _SOFT_RE.search(folded):
        return Ending("e" if folded[-2] == "a" else "ü", folded[-1])
    possessive = label in ("KURUM", "ADRES") and (
        folded.endswith("sepeti") or (len(parts) > 1 and bool(_POSSESSIVE_RE.search(folded)))
    )
    return Ending(_last_vowel(folded), folded[-1], possessive)


def _last_vowel(word: str) -> str:
    return next((c for c in reversed(word) if c in _VOWELS), "")


# ----------------------------------------------------------------------- suffixes


def _write(template: str, ending: Ending) -> str:
    vowel, last, possessive = ending
    out = ""
    for c in template:
        after_vowel = last in _VOWELS
        if c in "YNX?":
            if c in "X?" and possessive and not out:
                c = "n"
            elif c == "X" or not after_vowel:
                continue
            else:
                c = "n" if c == "N" else "y"
        elif c == "A":
            c = "a" if vowel in _BACK else "e"
        elif c == "I":
            c = _HIGH[vowel]
        elif c in "DC":
            hard = last in "fstkçşhp"
            c = {"D": "dt", "C": "cç"}[c][hard]
        out += c
        last = c
        vowel = c if c in _VOWELS else vowel
    return out


@cache
def _known() -> dict[str, str]:
    """Every written form of every template."""
    endings = [Ending(v, x) for v in _VOWELS for x in (v, "n", "t")]
    endings += [Ending(v, v, True) for v in "ıiuü"]
    return {_write(t, e): t for t in TEMPLATES for e in endings}


def fit(suffix: str, value: str, label: str) -> str:
    """The same suffix in the form that follows ``value``. Unknown ones are not changed."""
    template = _known().get(_lower(suffix))
    ending = ending_of(value, label)
    if template is None or ending is None:
        return suffix
    written = _write(template, ending)
    if suffix.isupper():
        return written.replace("i", "İ").upper()
    return written
