"""Rule-based detectors for structured Turkish PII.

Each detector finds candidates with a regex, then validates them (checksum, ranges,
context). Context words matter as much as patterns: an 11-digit number after
"sipariş no" is an order number even if its TCKN checksum happens to pass.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator

from trpii.detect.rules.checksums import is_valid_iban, is_valid_vkn, luhn_ok
from trpii.detect.rules.tckn import is_valid_tckn
from trpii.types import Span

_D = r"(?<![\w.,/-])"  # left boundary: not inside a longer token
_E = r"(?![\w/-]|[.,]\d)"  # right boundary

# Words that, shortly BEFORE a number, mean it is NOT personal (order no, policy no ...).
_NON_PII_CONTEXT = re.compile(
    r"(sipari[şs]|abone|takip|fatura|protokol|sicil|poli[çc]e|esas|dosya|talep|ba[şs]vuru|"
    r"[üu]r[üu]n|seri|model|referans|kargo|g[öo]nderi|m[üu][şs]teri|kod)\w*\s*(no|numara\w*|num\.?)?\s*[:.]?\s*$",
    re.IGNORECASE,
)


def _before(text: str, start: int, n: int = 30) -> str:
    return text[max(0, start - n) : start]


def _non_pii_context(text: str, start: int) -> bool:
    return bool(_NON_PII_CONTEXT.search(_before(text, start, 40)))


def _digits(s: str) -> str:
    return "".join(c for c in s if c.isdigit())


# ------------------------------------------------------------------ detectors

_TCKN_RE = re.compile(_D + r"[1-9]\d{10}" + _E)


def tckn(text: str) -> Iterator[Span]:
    for m in _TCKN_RE.finditer(text):
        if is_valid_tckn(m.group()) and not _non_pii_context(text, m.start()):
            yield Span(m.start(), m.end(), "TCKN", 0.99, "rules")


_VKN_RE = re.compile(_D + r"\d{10}" + _E)
_VKN_CTX = re.compile(r"(vergi|vkn|v\.k\.n)", re.IGNORECASE)


def vkn(text: str) -> Iterator[Span]:
    for m in _VKN_RE.finditer(text):
        ctx = _before(text, m.start(), 40) + " " + text[m.end() : m.end() + 25]
        if is_valid_vkn(m.group()) and _VKN_CTX.search(ctx):
            yield Span(m.start(), m.end(), "VKN", 0.95, "rules")


_IBAN_RE = re.compile(_D + r"TR\d{2}(?:[ ]?\d{4}){5}[ ]?\d{2}" + _E, re.IGNORECASE)


def iban(text: str) -> Iterator[Span]:
    for m in _IBAN_RE.finditer(text):
        if is_valid_iban(m.group()):
            yield Span(m.start(), m.end(), "IBAN", 0.99, "rules")


_CARD_RE = re.compile(_D + r"\d{4}(?:[ -]?\d{4}){3}" + _E)


def card(text: str) -> Iterator[Span]:
    for m in _CARD_RE.finditer(text):
        d = _digits(m.group())
        network_ok = d[0] in "3456" or d.startswith("9792")
        if network_ok and luhn_ok(d) and not _non_pii_context(text, m.start()):
            yield Span(m.start(), m.end(), "KART", 0.97, "rules")


_SEP = r"[ .\-]?"
_PHONE_RE = re.compile(
    _D
    + r"(?:"
    # +90 / 0090 / 0 prefixes, optional parentheses around area code
    + r"(?:\+90|0090)[ ]?\(?0?[2-5]\d{2}\)?"
    + r"|\(0?[2-5]\d{2}\)"
    + r"|0?[2-5]\d{2}"
    + r")"
    + _SEP + r"\d{3}" + _SEP + r"\d{2}" + _SEP + r"\d{2}"
    + r"|" + _D + r"0?8[05]0" + _SEP + r"\d{3}" + _SEP + r"\d{2}" + _SEP + r"\d{2}"
    + r"|" + _D + r"444" + _SEP + r"\d{1,2}" + _SEP + r"\d{2,3}"
    + _E
)  # fmt: skip
_AREA_OK = re.compile(r"^(5\d\d|2[1-9]\d|3[1-9]\d|4[1-9]\d|8[05]0|444)")


def phone(text: str) -> Iterator[Span]:
    for m in _PHONE_RE.finditer(text):
        d = _digits(m.group())
        if d.startswith("90") and len(d) == 12:
            d = d[2:]
        elif d.startswith("0090"):
            d = d[4:]
        d = d.lstrip("0")
        if d.startswith("444"):
            if len(d) == 7:
                yield Span(m.start(), m.end(), "TELEFON", 0.8, "rules")
            continue
        if len(d) != 10 or not _AREA_OK.match(d) or _non_pii_context(text, m.start()):
            continue
        yield Span(m.start(), m.end(), "TELEFON", 0.92, "rules")


_EMAIL_RE = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+(?<![.])", re.UNICODE)


def email(text: str) -> Iterator[Span]:
    for m in _EMAIL_RE.finditer(text):
        yield Span(m.start(), m.end(), "EPOSTA", 0.98, "rules")


_PLATE_LETTERS = "ABCDEFGHIJKLMNOPRSTUVYZ"
_UNITS = {"TL", "KG", "GB", "MB", "CM", "KM", "MM", "DK", "SN", "GR", "LT", "ML"}
_PLATE_RE = re.compile(
    r"(?<![\w.,/-])(0[1-9]|[1-7]\d|8[01])([ ]?)([A-Za-zıİ]{1,3})\2(\d{2,4})(?![\w/-]|[.,]\d)"
)


_PLATE_CTX = re.compile(r"plaka|ara[çc]|otopark|trafik|ceza|ruhsat")


def plate(text: str) -> Iterator[Span]:
    for m in _PLATE_RE.finditer(text):
        letters, digits = m.group(3), m.group(4)
        up = letters.upper().replace("İ", "I")  # 'ı'.upper() is already 'I'
        if any(c not in _PLATE_LETTERS for c in up):
            continue
        near = text[max(0, m.start() - 40) : m.end() + 40].lower()
        # "12 TL 500" is money, "34 KM 120" a distance: unit-like letters need "plaka" nearby
        if up in _UNITS and "plaka" not in near:
            continue
        n = len(up)
        if (n == 1 and len(digits) not in (4, 5)) or (n == 2 and len(digits) not in (3, 4)):
            continue
        if n == 3 and len(digits) not in (2, 3):
            continue
        # lowercase plates only when the text calls it a plate
        if letters != up and not _PLATE_CTX.search(near):
            continue
        yield Span(m.start(), m.end(), "PLAKA", 0.9, "rules")


_IPV4_RE = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w]|\.\d)")
_IPV6_RE = re.compile(r"(?<![\w:])(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}(?![\w:])")


def ip(text: str) -> Iterator[Span]:
    for m in _IPV4_RE.finditer(text):
        parts = [int(p) for p in m.group().split(".")]
        if all(p <= 255 for p in parts) and not re.search(
            r"(s[üu]r[üu]m|versiyon|v)\s*$", _before(text, m.start(), 12), re.I
        ):
            yield Span(m.start(), m.end(), "IP", 0.9, "rules")
    for m in _IPV6_RE.finditer(text):
        yield Span(m.start(), m.end(), "IP", 0.9, "rules")


_AYLAR = (
    r"(?:ocak|[şs]ubat|mart|nisan|may[ıi]s|haziran|temmuz|a[ğg]ustos|eyl[üu]l|ekim"
    r"|kas[ıi]m|aral[ıi]k)"
)
_DATE_RE = re.compile(
    r"(?<![\w.])(?:"
    r"\d{1,2}[./-]\d{1,2}[./-](?:19|20)\d{2}"
    r"|(?:19|20)\d{2}-\d{2}-\d{2}"
    r"|\d{1,2} " + _AYLAR + r" (?:19|20)\d{2}"
    r")(?![\w]|[.,]\d)",
    re.IGNORECASE,
)
_BIRTH_CTX = re.compile(r"do[ğg](um|du)|d\.\s?t\.", re.IGNORECASE)


def birth_date(text: str) -> Iterator[Span]:
    for m in _DATE_RE.finditer(text):
        ctx = _before(text, m.start(), 60) + " " + text[m.end() : m.end() + 15]
        if _BIRTH_CTX.search(ctx):
            yield Span(m.start(), m.end(), "DOGUM_TARIHI", 0.88, "rules")


_PASSPORT_RE = re.compile(r"(?<![\w])[A-Za-z]\d{7,8}(?![\w])")


def passport(text: str) -> Iterator[Span]:
    for m in _PASSPORT_RE.finditer(text):
        ctx = _before(text, m.start(), 40) + " " + text[m.end() : m.end() + 25]
        if re.search(r"pasaport", ctx, re.IGNORECASE):
            yield Span(m.start(), m.end(), "PASAPORT", 0.9, "rules")


DETECTORS: dict[str, Callable[[str], Iterator[Span]]] = {
    "IBAN": iban,
    "KART": card,
    "TCKN": tckn,
    "VKN": vkn,
    "TELEFON": phone,
    "EPOSTA": email,
    "PLAKA": plate,
    "IP": ip,
    "DOGUM_TARIHI": birth_date,
    "PASAPORT": passport,
}
