"""Numbers and e-mail addresses written the way they are spoken.

Speech recognition often writes "sıfır beş yüz otuz iki ..." instead of "0532 ...". Each run
of number words is turned into digits and handed to the ordinary rules, so the same
validation applies.

The words alone do not always fix the digits: "yirmi yedi" is 27 or 20-7. So a run is read in
every way that gives a number of the wanted length. Which reading was meant does not matter
for masking, only where the number starts and ends. Because of this, and because one misheard
digit breaks a checksum, a number of the right length shortly after "TC", "IBAN", "kart" or
"vergi" is accepted without its checksum.
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from itertools import islice, pairwise
from typing import NamedTuple

from trpii.detect.rules.detectors import DETECTORS, _non_pii_context
from trpii.normalize.fold import SUFFIX, fold
from trpii.types import Span

_UNITS = {
    "bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8, "dokuz": 9
}  # fmt: skip
_TENS = {
    "on": 10, "yirmi": 20, "otuz": 30, "kirk": 40, "elli": 50, "altmis": 60, "yetmis": 70,
    "seksen": 80, "doksan": 90,
}  # fmt: skip
_WORDS = sorted([*_UNITS, *_TENS, "sifir", "yuz", "bin", "cift", "arti"], key=len, reverse=True)
_WORD_RE = re.compile("|".join(_WORDS))
# Digits only as a whole: split at will, 30 of them would keep the pattern busy for hours.
_TOKEN = rf"(?:{'|'.join(_WORDS)}|\d+(?!\d))"
_TOKEN_RE = re.compile(_TOKEN)
# Pauses and hesitation between two parts of one number.
_GAP = r"[\s,.\-]*(?:(?:i{2,}|e{2,}|h?mm+|sey)[\s,.]+)*"
_RUN_RE = re.compile(
    rf"(?<!\w)(?P<tr>(?:te\s?re|tr)[\s,.]*)?(?P<run>{_TOKEN}(?:{_GAP}{_TOKEN})*)(?={SUFFIX}?(?!\w))"
)

_MONTH = "ocak|subat|mart|nisan|mayis|haziran|temmuz|agustos|eylul|ekim|kasim|aralik"
_MONTH_GAP_RE = re.compile(rf"\s+(?:{_MONTH})\s+")
_YEAR_RE = re.compile(r"(?:bin dokuz yuz|iki bin)(?: [a-z]+){0,2}|(?:19|20)\d\d")
_NUMERIC_DATE_RE = re.compile(rf"(?:\w+ ){{2,4}}(?:{_YEAR_RE.pattern})")
_BIRTH_RE = re.compile(r"\bdog(?:um|du)")

_EMAIL_RE = re.compile(
    r"(?<!\w)\w+(?:\s(?:nokta|alt\s(?:cizgi|tire)|tire)\s\w+){0,8}"
    r"\s(?:et|at|et\sisareti|kuyruklu\sa)\s\w+(?:\snokta\s(?:com|net|org|edu|gov|tr))+(?!\w)"
)

# (words shortly before the number, digit counts, label); first match wins.
_CONTEXT = [
    (re.compile(r"\biban"), range(22, 27), "IBAN"),
    (re.compile(r"\bvergi|\bvkn"), range(10, 11), "VKN"),
    (re.compile(r"\bt\.?\s?c\b|\btece\b|\bkimlik"), range(11, 12), "TCKN"),
    (re.compile(r"\bkart"), range(15, 17), "KART"),
]
_PHONE_CONTEXT = re.compile(r"\b(?:tel|numara|cep|hat|ara|ulas)")
_MAX_READINGS = 200


class _Token(NamedTuple):
    text: str
    start: int
    end: int
    breaks: bool  # a comma or full stop before it: a new number starts here


def _tokens(folded: str, start: int, end: int) -> list[_Token]:
    out: list[_Token] = []
    for m in _TOKEN_RE.finditer(folded, start, end):
        gap = folded[out[-1].end : m.start()] if out else ""
        out.append(_Token(m.group(), m.start(), m.end(), bool(re.search(r"[,.\-]", gap))))
    return out


def _options(tokens: list[_Token], i: int) -> list[tuple[int, str]]:
    """Numbers that can start at token i, longest first: (next token, digits)."""
    word = tokens[i].text
    if word.isdigit():
        return [(i + 1, word)]
    if word in ("arti", "sifir"):
        return [(i + 1, "+" if word == "arti" else "0")]

    def at(k: int) -> str:
        return tokens[k].text if k < len(tokens) and not tokens[k].breaks else ""

    if word == "cift":
        twice = "0" if at(i + 1) == "sifir" else str(_UNITS.get(at(i + 1), ""))
        return [(i + 2, twice * 2)] if twice else []
    out: list[tuple[int, str]] = []
    k, value = i, 0
    if word in _UNITS:
        k, value = i + 1, _UNITS[word]
        out.append((k, str(value)))
        if at(k) != "yuz":
            return out
        k, value = k + 1, value * 100
        out.append((k, str(value)))
    elif word == "yuz":
        k, value = i + 1, 100
        out.append((k, "100"))
    for table in (_TENS, _UNITS):
        nxt = word if k == i else at(k)
        if nxt in table:
            k, value = k + 1, value + table[nxt]
            out.append((k, str(value)))
    return out[::-1]


def _readings(tokens: list[_Token], length: int) -> Iterator[str]:
    """Every way to read all the tokens as exactly ``length`` digits."""
    n = len(tokens)
    if n > 2 * length + 2:  # "yedi yüz elli iki": at most four words for three digits
        return
    options = [_options(tokens, i) for i in range(n)]
    lengths: list[set[int]] = [set() for _ in range(n)] + [{0}]
    for i in reversed(range(n)):
        for j, digits in options[i]:
            lengths[i] |= {len(digits.lstrip("+")) + rest for rest in lengths[j]}

    def walk(i: int, left: int) -> Iterator[str]:
        if i == n:
            yield ""
            return
        for j, digits in options[i]:
            rest = left - len(digits.lstrip("+"))
            if rest in lengths[j]:
                for tail in walk(j, rest):
                    yield digits + tail

    if length in lengths[0]:
        yield from walk(0, length)


def _is(label: str, text: str, start: int, number: str) -> bool:
    """Would the ordinary rule accept this number at this place in the text?"""
    candidate = f"{text[max(0, start - 60) : start].rstrip()} {number} "
    end = len(candidate) - 1
    return any((s.start, s.end) == (end - len(number), end) for s in DETECTORS[label](candidate))


def _is_phone(text: str, tokens: list[_Token], lengths: tuple[int, ...]) -> bool:
    return any(
        _is("TELEFON", text, tokens[0].start, number)
        for length in lengths
        for number in islice(_readings(tokens, length), _MAX_READINGS)
    )


def _prefixed_phone(text: str, tokens: list[_Token]) -> list[_Token]:
    """A phone number with 0, 00 or +90 at the start of the tokens; empty if there is none."""
    if tokens and (tokens[0].text in ("sifir", "arti", "cift") or tokens[0].text[0] == "0"):
        for cut in range(3):
            part = tokens[: len(tokens) - cut]
            if len(part) > 1 and _is_phone(text, part, (11, 12, 14)):
                return part
    return []


def _number(
    text: str, folded: str, tokens: list[_Token], tr: bool
) -> tuple[list[_Token], str] | None:
    """The tokens that form a personal number, and its label."""
    if tr and any(any(_readings(tokens, k)) for k in range(22, 27)):
        return tokens, "IBAN"

    if part := _prefixed_phone(text, tokens):
        return part, "TELEFON"
    start = tokens[0].start
    before = folded[max(0, start - 40) : start]
    for context, lengths, label in _CONTEXT:
        if context.search(before) and any(any(_readings(tokens, k)) for k in lengths):
            return tokens, label
    for skip in range(1, 4):  # a stray number word: "numaram bir, sıfır beş yüz ..."
        if part := _prefixed_phone(text, tokens[skip:]):
            return part, "TELEFON"
    if _PHONE_CONTEXT.search(before + " " + folded[tokens[-1].end : tokens[-1].end + 25]):
        return (tokens, "TELEFON") if _is_phone(text, tokens, (10,)) else None
    for label, length in (("TCKN", 11), ("KART", 16)):
        # Without context only the plainest reading, or a checksum would pass by luck.
        number = next(_readings(tokens, length), "")
        if number and _is(label, text, start, number):
            return tokens, label
    return None


def _birth_dates(folded: str, runs: list[re.Match[str]]) -> Iterator[Span]:
    def words(m: re.Match[str]) -> str:
        return " ".join(_TOKEN_RE.findall(m.group("run")))

    for a, b in pairwise(runs):  # "on iki mart bin dokuz yüz seksen"
        if not _MONTH_GAP_RE.fullmatch(folded, a.end("run"), b.start("run")):
            continue
        near = folded[max(0, a.start() - 60) : a.start()] + " " + folded[b.end() : b.end() + 15]
        if not _BIRTH_RE.search(near) or not _YEAR_RE.fullmatch(words(b)):
            continue
        tokens = _tokens(folded, *a.span("run"))
        day = tokens[-2:] if len(tokens) > 1 and tokens[-2].text in _TENS else tokens[-1:]
        yield Span(day[0].start, b.end("run"), "DOGUM_TARIHI", 0.85, "rules")
    for m in runs:  # "on iki sıfır üç bin dokuz yüz seksen"
        near = folded[max(0, m.start() - 60) : m.start()]
        if _NUMERIC_DATE_RE.fullmatch(words(m)) and _BIRTH_RE.search(near):
            yield Span(*m.span("run"), "DOGUM_TARIHI", 0.8, "rules")


def spoken(text: str) -> list[Span]:
    """Personal data given in spoken form. Offsets index the input string."""
    folded = fold(text)
    out = [Span(m.start(), m.end(), "EPOSTA", 0.9, "rules") for m in _EMAIL_RE.finditer(folded)]
    runs = list(_RUN_RE.finditer(folded))
    out += [s for s in _birth_dates(folded, runs) if _WORD_RE.search(folded, s.start, s.end)]
    for m in runs:
        tokens = _tokens(folded, *m.span("run"))
        if (
            all(t.text.isdigit() for t in tokens)  # left to the ordinary rules
            or any(t.text == "bin" for t in tokens)  # an amount or a year
            or _non_pii_context(text, m.start())
        ):
            continue
        found = _number(text, folded, tokens, bool(m.group("tr")))
        if found:
            part, label = found
            start = m.start() if label == "IBAN" else part[0].start
            out.append(Span(start, part[-1].end, label, 0.85, "rules"))
    return out
