"""Rule-based detectors for structured Turkish PII.

Each detector finds candidates with a regex, then validates them (checksum, ranges,
context). Context words matter as much as patterns: an 11-digit number after
"sipariş no" is an order number even if its TCKN checksum happens to pass.

The other way round, a number that the text itself calls a TCKN, an IBAN or a card number is
masked even when its checksum fails: with one mistyped digit it still points to a person.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator

from trpii.detect.rules.checksums import is_valid_iban, is_valid_vkn, luhn_ok
from trpii.detect.rules.tckn import is_valid_tckn
from trpii.types import Span

# Words that, shortly BEFORE a number, mean it is NOT personal (order no, policy no ...).
_NON_PII_CONTEXT = re.compile(
    r"(sipari[şs]|abone|takip|fatura|protokol|sicil|poli[çc]e|esas|dosya|talep|ba[şs]vuru|"
    r"[üu]r[üu]n|seri|model|referans|kargo|g[öo]nderi|m[üu][şs]teri|kod)\w*\s*(no|numara\w*|num\.?)?\s*[:.]?\s*$",
    re.IGNORECASE,
)


# The same for a number that is clearly written as a phone number. A bare "müşteri" or "kargo" says
# nothing about it ("Müşteri: 0532 ..."); "müşteri no" does.
_NON_PII_PHONE = re.compile(
    r"(?:(?:sipari[şs]|abone|takip|fatura|protokol|sicil|poli[çc]e|esas|seri|model|referans)\w*"
    r"(?:\s*(?:no|numara\w*|num\.?))?"
    r"|(?:dosya|talep|ba[şs]vuru|[üu]r[üu]n|kargo|g[öo]nderi|m[üu][şs]teri)\w*"
    r"\s*(?:no|numara\w*|num\.?|kodu?)|\bkodu?)\s*[:.]?\s*$",
    re.IGNORECASE,
)

# "5321234567 numaralı sipariş": the words after a number say the same.
_NON_PII_AFTER = re.compile(
    r"\s*(?:numaral[ıi]|nolu|no'?lu)\s+(?:sipari[şs]|abone|takip|fatura|poli[çc]e|dosya|talep|"
    r"ba[şs]vuru|kargo|g[öo]nderi|protokol|bilet|rezervasyon)",
    re.IGNORECASE,
)

# Words that may touch a number: "TC12345678901", "tel.0532...", "IBAN:TR...".
_TOUCHING = re.compile(
    r"(?<![^\W_])(?:tc|t\.c|tckn|vkn|no|num|numara|tel|telefon|gsm|cep|fax|faks|kart|iban|kimlik)$",
    re.IGNORECASE,
)


def _starts_clean(text: str, start: int) -> bool:
    """Is this the beginning of a number, and not the inside of a longer number or a code?"""
    head = text[max(0, start - 12) : start]
    if not head or head[-1].isspace() or head[-1] in "([{<>:;=\"'’“”*|•…!?":
        return True
    if head[-1].isalpha():
        return bool(_TOUCHING.search(head))
    if head[-1] not in ",/-._" or len(head) < 2:
        return len(head) == 1 and head in ",/-._"
    if _TOUCHING.search(head[:-1]) or head[-2].isspace():
        return True
    if head[-2].isdigit():  # "0532 111 22 33/0533 ..." is a list, "2026/12345678950" a case number
        return head[-1] in ",/" and text[start] in "0+"
    if head[-1] in ",/" or not head[-2].isalpha():
        return True
    word = re.split(r"[^\w]", head[:-1])[-1]
    return not (word.isupper() and len(word) <= 4)  # "FT-5321234567" is a code


def _before(text: str, start: int, n: int = 30) -> str:
    return text[max(0, start - n) : start]


def _non_pii_context(text: str, start: int) -> bool:
    return bool(_NON_PII_CONTEXT.search(_before(text, start, 40)))


def _digits(s: str) -> str:
    return "".join(c for c in s if c.isdigit())


# ------------------------------------------------------------------ detectors

_GAP = r"[ .\-]{0,2}"  # between two groups of one number

_TCKN_RE = re.compile(
    r"(?<!\d)[1-9](?:\d{10}|\d{2}(?P<sep>[ .\-])\d{3}(?P=sep)\d{3}(?P=sep)\d{2})"
    r"(?!\d|[.,/-]\d|[/-]\w|[^\W\d_])"
)
_TC = r"(?<![^\W_])t\.?\s?c\b\.?(?:['’]\w{1,3})?"
# The text calls the number that follows (or that it follows) an identity number.
_TCKN_SAID = re.compile(
    r"(?:(?:\btckn|kimlik)[^\d\n!?]{0,25}"
    rf"|{_TC}[\s:=/.\-]*(?:(?:no|num)\w*(?:['’]\w{{1,4}})?)?[\s:=/.\-]*)$",
    re.IGNORECASE,
)
_TCKN_SAID_AFTER = re.compile(
    r"\s*(?:['’]\w+\s*)?(?:t\.?\s?c\.?\s*)?(?:kimlik|tckn)", re.IGNORECASE
)


_TCKN_ANY_RE = re.compile(rf"(?<!\d)[1-9](?:{_GAP}\d){{10}}(?!\d|{_GAP}\d)")


def tckn(text: str) -> Iterator[Span]:
    for m in _TCKN_ANY_RE.finditer(text):  # in any grouping, when the text calls it a TCKN
        if _TCKN_SAID.search(_before(text, m.start(), 45)) and not _non_pii_context(
            text, m.start()
        ):
            yield Span(m.start(), m.end(), "TCKN", 0.8, "rules")
    for m in _TCKN_RE.finditer(text):
        if not _starts_clean(text, m.start()) or _non_pii_context(text, m.start()):
            continue
        if is_valid_tckn(_digits(m.group())):
            yield Span(m.start(), m.end(), "TCKN", 0.99, "rules")
        elif _TCKN_SAID.search(_before(text, m.start(), 45)) or _TCKN_SAID_AFTER.match(
            text, m.end()
        ):
            yield Span(m.start(), m.end(), "TCKN", 0.8, "rules")


_VKN_RE = re.compile(r"(?<!\d)(?:\d{10}|\d{3}[ .\-]\d{3}[ .\-]\d{2}[ .\-]?\d{2})(?![\w/-]|[.,]\d)")
_VKN_CTX = re.compile(r"(vergi|vkn|v\.k\.n)", re.IGNORECASE)
_VKN_SAID = re.compile(
    r"(?:\bvkn|\bv\.k\.n|vergi[^\d\n!?]{0,20}(?:no|num))[^\d\n!?]{0,15}$", re.IGNORECASE
)


def vkn(text: str) -> Iterator[Span]:
    for m in _VKN_RE.finditer(text):
        if not _starts_clean(text, m.start()):
            continue
        ctx = _before(text, m.start(), 40) + " " + text[m.end() : m.end() + 25]
        if _VKN_SAID.search(_before(text, m.start(), 45)):
            yield Span(m.start(), m.end(), "VKN", 0.9, "rules")
        elif is_valid_vkn(m.group()) and _VKN_CTX.search(ctx):
            yield Span(m.start(), m.end(), "VKN", 0.95, "rules")


# TR and 24 digits look like nothing else, so neither the grouping nor the checksum has to be
# right. A digit may also be missing or one too many.
_IBAN_RE = re.compile(
    r"(?<![^\W_])TR(?:[\s.\-]{0,2}\d){24}(?![^\W_])"
    r"|(?<![^\W_])TR(?:[\s.\-]{0,2}\d){22,26}(?![^\W_])",
    re.IGNORECASE,
)
_IBAN_BARE_RE = re.compile(rf"(?<!\d)\d(?:{_GAP}\d){{23}}(?!\d|{_GAP}\d)")  # "TR" left out


def iban(text: str) -> Iterator[Span]:
    for m in _IBAN_RE.finditer(text):
        yield Span(m.start(), m.end(), "IBAN", 0.99 if is_valid_iban(m.group()) else 0.9, "rules")
    for m in _IBAN_BARE_RE.finditer(text):
        if is_valid_iban("TR" + _digits(m.group())) or re.search(
            r"iban", _before(text, m.start(), 60), re.IGNORECASE
        ):
            yield Span(m.start(), m.end(), "IBAN", 0.9, "rules")


_CARD_RE = re.compile(
    rf"(?<!\d)(?:\d{{4}}(?:{_GAP}\d{{4}}){{3}}|3[47]\d{{2}}{_GAP}\d{{6}}{_GAP}\d{{5}})"
    r"(?![\w/-]|[.,]\d)"
)
_CARD_SAID = re.compile(r"\bkart[^\d\n!?]{0,25}$", re.IGNORECASE)
_CARD_SAID_AFTER = re.compile(r"\s*(?:numaral\w*|nolu|no'?lu)\s+(?:\w+\s+)?kart", re.IGNORECASE)


def card(text: str) -> Iterator[Span]:
    for m in _CARD_RE.finditer(text):
        d = _digits(m.group())
        network_ok = d[0] in "3456" or d.startswith("9792")
        if not network_ok or not _starts_clean(text, m.start()):
            continue
        said = _CARD_SAID.search(_before(text, m.start(), 45)) or _CARD_SAID_AFTER.match(
            text, m.end()
        )
        if (said or luhn_ok(d)) and not _NON_PII_PHONE.search(_before(text, m.start(), 40)):
            yield Span(m.start(), m.end(), "KART", 0.97 if luhn_ok(d) else 0.8, "rules")


_SEP = r"[ .\-]?"
_PHONE_END = r"(?!\d|\.\d|,[1-9])"  # not the beginning of a longer number or of an amount
_PHONE_RE = re.compile(
    r"(?<!\d)(?:"
    # +90 / 0090 / 90 / 0 prefixes, optional parentheses around the area code
    r"(?:(?:\+|00)90\)?[ .\-]?|90[ .\-]?(?=\(?0?5)|0[ .\-]?)?(?:\(0?[2-5]\d{2}\)|0?[2-5]\d{2})"
    + rf"{_GAP}\d{{3}}" + _SEP + r"\d{2}" + _SEP + r"\d{2}"
    # a mobile number with a prefix, in any grouping: "0532 12 34 567"
    + rf"|(?:(?:\+|00)90 ?|90 ?|0 ?)\(?5\d{{2}}\)?(?:{_GAP}\d){{7}}"
    + r"|0?8[05]0" + _SEP + r"\d{3}" + _SEP + r"\d{2}" + _SEP + r"\d{2}"
    + r"|444" + _SEP + r"\d{1,2}" + _SEP + r"\d{2,3}"
    + r")" + _PHONE_END
)  # fmt: skip
_AREA_OK = re.compile(r"^(5\d\d|2[1-9]\d|3[1-9]\d|4[1-9]\d|8[05]0|444)")


def phone(text: str) -> Iterator[Span]:
    for m in _PHONE_RE.finditer(text):
        start = m.start() - (text[m.start() - 1 : m.start()] == "+")
        if text[start] == "(" or _starts_clean(text, start):
            d = _digits(m.group())
            if d.startswith("90") and len(d) in (12, 13):
                d = d[2:]
            elif d.startswith("0090"):
                d = d[4:]
            dialled = m.group()[0] in "+0(" or len(_digits(m.group())) > 10
            d = d.lstrip("0")
            if d.startswith("444"):
                if len(d) == 7:
                    yield Span(m.start(), m.end(), "TELEFON", 0.8, "rules")
                continue
            if len(d) != 10 or not _AREA_OK.match(d):
                continue
            # 0532 123 45 67 is a phone number whatever stands before it; 05321234567 after
            # "sipariş no" may be an order number, and so may 5321234567 after "müşteri".
            if not (dialled and re.search(r"\d\D+\d", m.group())):
                not_phone = _NON_PII_PHONE if dialled else _NON_PII_CONTEXT
                if not_phone.search(_before(text, m.start(), 40)):
                    continue
                if not dialled and _NON_PII_AFTER.match(text, m.end()):
                    continue
            yield Span(m.start(), m.end(), "TELEFON", 0.92, "rules")


_EMAIL_RE = re.compile(
    r"(?<![\w.+-])[\w.+-]+(?:@[\w-]+(?:\.[\w-]+)+"
    # "ali @ gmail.com", "ali(at)gmail.com", "ali [at] gmail.com"
    r"|(?: ?@ ?| ?[(\[](?:at|et)[)\]] ?)[\w-]+(?:(?:\.| ?[(\[](?:dot|nokta)[)\]] ?)[\w-]+)*"
    r"(?:\.| ?[(\[](?:dot|nokta)[)\]] ?)[^\W\d_]{2,})",
    re.IGNORECASE,
)


def email(text: str) -> Iterator[Span]:
    for m in _EMAIL_RE.finditer(text):
        yield Span(m.start(), m.end(), "EPOSTA", 0.98, "rules")


_PLATE_LETTERS = "ABCDEFGHIJKLMNOPRSTUVYZ"
_UNITS = {"TL", "KG", "GB", "MB", "CM", "KM", "MM", "DK", "SN", "GR", "LT", "ML"}
_PLATE_RE = re.compile(
    r"(?<![\w.,/-])(0[1-9]|[1-7]\d|8[01])([ .\-]?)([A-Za-zıİ]{1,3})\2(\d{2,4})(?![\w/-]|[.,]\d)"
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
        if m.group(2) in (".", "-") and not _PLATE_CTX.search(near):  # "42-XL-1000" is a product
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
    r"|kas[ıi]m|aral[ıi]k|oca|[şs]ub|mar|nis|may|haz|tem|a[ğg]u|eyl|eki|kas|ara)\.?"
)
_DATE_RE = re.compile(
    r"(?<![\w.])(?:"
    r"\d{1,2}[./-]\d{1,2}[./-](?:(?:19|20)\d{2}|\d{2})"
    r"|(?:19|20)\d{2}-\d{2}-\d{2}"
    r"|\d{1,2} " + _AYLAR + r" (?:19|20)\d{2}"
    r")(?![\w]|[.,]\d)",
    re.IGNORECASE,
)
_BIRTH_CTX = re.compile(
    r"\bdo[ğg](um|du)|\bd\.\s?t\.|d[üu]nyaya gel"
    # mistyped: "doğym tarihi", "Dğoum tarihi"; not "değişim tarihi" or "dolum tarihi"
    r"|\bd(?=\w*[ğg])(?=\w*o)\w{2,4}m\w{0,2} tarih",
    re.IGNORECASE,
)


def birth_date(text: str) -> Iterator[Span]:
    for m in _DATE_RE.finditer(text):
        ctx = _before(text, m.start(), 60) + " " + text[m.end() : m.end() + 15]
        if "geldi" in text[m.end() : m.end() + 60]:  # "18 Mart 2001'de Antalya'da dünyaya geldim"
            ctx += text[m.end() : m.end() + 60]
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
