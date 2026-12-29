"""Personal data in the output of speech recognition (Whisper).

Whisper writes dictated numbers as digits, but cuts them up in its own way and may add or lose
a digit: "215.78 156.50.0", "533-650-690-751", "57YH-276". Patterns and checksums of written
text do not fit these. Here a long chain of digits is labelled by the words around it
("TC", "telefon", "kart" ...) and by its length, with some tolerance.

These rules would raise false alarms in typed text, so they are used only in speech mode.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from trpii.detect.rules.checksums import luhn_ok
from trpii.detect.rules.tckn import is_valid_tckn
from trpii.normalize.fold import fold
from trpii.types import Span

_CHAIN_RE = re.compile(r"(?<!\d)\d+(?:(?:[ .\-]|, | ?- ?)\d+)*")
_DATE_START_RE = re.compile(r"\d{1,2}[.\-]\d{1,2}[.\-](?:19|20)\d\d(?!\d)")
_AMOUNT_RE = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?(?= ?(?:tl|lira|euro|dolar))")
# "TR 79 ...", also misheard: "TV 81 ...", "de R41 ...", "E60 ...".
_IBAN_START_RE = re.compile(r"(?<!\w)(?:t[a-z]|d[ea] ?r|[a-z])[ \-]*\Z")

_PLUS_RE = re.compile(r"(?:\+|(?<!\w)arti) ?\Z")
# "12 milyar 345 milyon 678 bin 901" for 12345678901
_LARGE_RE = re.compile(
    r"(?<![\d.])(\d{1,3}) milyar(?: (\d{1,3}) milyon)?(?: (\d{1,3}) bin)?(?: (\d{1,3}))?(?!\d|\.\d)"
    r"(?! ?(?:tl|lira|euro|dolar))"
)

_NUMBER = r"(?:\w* ?(?:no|num|numara\w*|kod\w*)\b)?"
_IBAN, _TCKN, _VKN, _KART, _TELEFON = "IBAN", "TCKN", "VKN", "KART", "TELEFON"
_NOT_PERSONAL = "-"
# What the words before a number say about it. The match closest to the number decides.
_BEFORE = [
    (_IBAN, re.compile(r"i-?ban\w*")),
    (
        _TCKN,
        re.compile(
            r"(?<![a-z])t\.? ?c(?![a-z])|tece[kl]?(?![a-z])|kimlik|(?:sigorta|sgk|uye)\w* num"
        ),
    ),
    # "VKN" is heard as a word: "ve kene", "bekine", "bekleni", "beklenek".
    (_VKN, re.compile(r"vergi|vkn|(?<!\w)(?:bek(?:le)?|k)[ei]?n[ei]k?(?= *\Z)")),
    (_KART, re.compile(r"kart")),
    (_TELEFON, re.compile(r"tel(?!\w)|telefon|numara|(?<!\w)(?:cep|hat|gsm|whatsapp)")),
    (
        _NOT_PERSONAL,
        re.compile(
            r"(?:siparis|abone|takip|fatura|protokol|sicil|police|esas|dosya|basvuru|urun|seri"
            rf"|model|referans|kargo|gonderi|musteri|sokak|mahalle|surum)\w* ?{_NUMBER}"
        ),
    ),
]
_AFTER = [
    (
        _NOT_PERSONAL,
        re.compile(
            r"[\w']* ?(?:numaral\w* )?(?:takip|abone|fatura|siparis|dosya|police|gonderi|koli|seri)"
        ),
    ),
    (_TCKN, re.compile(r"[\w']* ?(?:t\.? ?c |kimlik)")),
    (_VKN, re.compile(r"[\w']* ?vergi")),
    (_KART, re.compile(r"[\w']* ?(?:numaral\w* )?(?:\w+ )?k?art")),
    (_TELEFON, re.compile(r"[\w']* ?(?:numara\w* ?)?(?:telefon|hat|cep|numara|\w*den ulas)")),
]
# Digits a number may have after one or two were lost or added.
_DIGITS = {
    _IBAN: range(18, 33),
    _TCKN: range(10, 14),
    _VKN: range(9, 12),
    _KART: range(14, 20),
    _TELEFON: range(10, 16),
}

# Codes start with 21-29, 3, 4 or 5; 9 is the country code. 20 would be a year: "2026-004417".
_PHONE_START_RE = re.compile(r"0*(?:2[1-9]|[3459])")

_PLATE_RE = re.compile(
    r"(?<![\w.])(?:0[1-9]|[1-7]\d|8[01])(?:'?(?P<mid>[a-z]{0,2}))?"
    r"[ \-.]{0,2}(?P<letters>[a-z]{0,3} ?[a-z]{0,4})[ \-.]{0,2}\d[\d.\-]{1,5}\d?(?![\d])"
)
_PLATE_NEAR_RE = re.compile(r"plaka|arac(?:im|i)?\w* *\Z")
_NOT_PLATE = re.compile(
    r"ocak|subat|mart|nisan|mayis|haz|tem|agus|eylul|ekim|kasim|aral|gun|saat|adet|kere|lira|tl"
)
_PASSPORT_RE = re.compile(r"(?<!\w)[a-z]{1,2}[ \-]?\d(?:[ \-.]?\d){6,10}(?!\d)")

_TLD = r"(?:com|net|org|edu|gov)(?:\.tr)?"
_UNDERSCORE = r"alt ?cizgi\w*"
_PROVIDER = r"(?:gmail|hotmail|outlook|yahoo|icloud|yandex)"
_EMAIL_RES = [
    # "burak alt çizgi sonmez 1979 at yandex.com", "durdana ucak. at hotmail.com"
    re.compile(
        rf"(?<![\w.])(?:[\w.]{{1,64}} (?:{_UNDERSCORE}|nokta|tire) )?[\w.]{{1,64}}(?: \d+)?"
        rf" (?:et|at) \w+\.{_TLD}(?!\w)"
    ),
    # the same with "et" lost or glued: "delal alt çizgi ozkan 1988'e diljot.com"
    re.compile(
        rf"(?<!\w)\w+ {_UNDERSCORE}(?:'\w+)?(?: \w+)?(?: \d+(?:'\w+)?)?"
        rf" (?:et ?|at ?)?\w+\.{_TLD}(?!\w)"
    ),
    # "elif.yilmaz.gmail.com"
    re.compile(rf"(?<![\w.@])[\w.]+\.{_PROVIDER}\.{_TLD}(?!\w)"),
    # "leyla.ahmedetmedikana.net", "leah01ethastane.net": the "@" is glued on both sides
    re.compile(rf"(?<![\w.@])(?!www)\w{{1,64}}(?:\.\w{{0,64}}|\d)[ea]t\w{{4,64}}\.{_TLD}(?!\w)"),
]
# "furkan.unal.com adresinden", "iletişim berivan.baris.jondohum": an e-mail address without
# its "@". A web site looks the same, so the text has to speak of an address.
_DOTTED_RE = re.compile(r"(?<![\w.@\-])[a-z][\w\-]*(?:\.[a-z][\w\-]*)+(?!\w)")
_MAIL_BEFORE_RE = re.compile(r"(?:mail|posta|iletisim|adres)\w*[ :]*\Z")
_MAIL_AFTER_RE = re.compile(r"[ ,']*(?:adres|uzerinden|hesab|mail)")

_COMPANY_TAIL_RE = re.compile(
    r" (?:(?:limited|limite?|anonim)\S* )?(?:sirketi|cirketi|holding|grup)"
)


class _Chain(NamedTuple):
    digits: str
    start: int
    end: int


def _label(folded: str, chain: _Chain) -> str | None:
    before = folded[max(0, chain.start - 45) : chain.start]
    after = folded[chain.end : chain.end + 32]
    n = len(chain.digits)

    hits = [
        (m.end(), label)
        for label, rx in _BEFORE
        for m in rx.finditer(before)
        # "abone numaram ...": only when it is said right before the number
        if label != _NOT_PERSONAL
        or len(before) - m.end() <= (15 if re.search("no|num|kod", m.group()) else 3)
    ]
    clues = [label for _, label in sorted(hits, reverse=True)]
    # "kimlik numaram": the nearest word says "a number", the one before it says which.
    clues = clues[: 2 if clues[:1] == [_TELEFON] else 1]
    clues += [label for label, rx in _AFTER if rx.match(after)]
    if _PLUS_RE.search(before) and 9 <= n <= 15:
        return _TELEFON
    if n >= 20 or (n >= 18 and _IBAN_START_RE.search(before)):
        return _IBAN  # nothing else is this long
    if n == 11 and is_valid_tckn(chain.digits) and _NOT_PERSONAL not in clues:
        return _TCKN
    if n == 16 and luhn_ok(chain.digits) and _NOT_PERSONAL not in clues:
        return _KART
    for label in clues:
        if label == _NOT_PERSONAL:
            return None
        if n in _DIGITS[label] and (label != _TELEFON or _PHONE_START_RE.match(chain.digits)):
            return label
    if not clues and 11 <= n <= 13 and re.match(r"0[2-5]", chain.digits):
        return _TELEFON  # a leading 0 is typical of dialled numbers
    return None


def _numbers(folded: str) -> list[Span]:
    out = []
    large = [
        (m, m[1] + "".join((part or "").zfill(3) for part in m.groups()[1:]))
        for m in _LARGE_RE.finditer(folded)
    ]
    plain = [(m, re.sub(r"\D", "", m.group())) for m in _CHAIN_RE.finditer(folded)]
    for m, digits in large + plain:
        start, end = m.span()
        chain = _Chain(digits, start, end)
        if len(chain.digits) < 9 or _DATE_START_RE.match(m.group()):
            continue
        if _AMOUNT_RE.match(folded, start):
            continue
        label = _label(folded, chain)
        if label is None:
            continue
        if label == _IBAN and (p := _IBAN_START_RE.search(folded, max(0, start - 6), start)):
            start = p.start()
        if label == _TELEFON and (p := _PLUS_RE.search(folded, max(0, start - 6), start)):
            start = p.start()
        out.append(Span(start, end, label, 0.8, "rules"))
    return out


def _plates(folded: str) -> list[Span]:
    out = []
    for m in _PLATE_RE.finditer(folded):
        near = folded[max(0, m.start() - 45) : m.start()]
        if not (_PLATE_NEAR_RE.search(near) or "plaka" in folded[m.end() : m.end() + 12]):
            continue
        if _NOT_PLATE.search(m["letters"]) or len(re.sub(r"\D", "", m.group())) < 4:
            continue
        out.append(Span(m.start(), m.end(), "PLAKA", 0.8, "rules"))
    return out


def _passports(folded: str) -> list[Span]:
    return [
        Span(m.start(), m.end(), "PASAPORT", 0.8, "rules")
        for m in _PASSPORT_RE.finditer(folded)
        if "pasaport" in folded[max(0, m.start() - 40) : m.end() + 25]
    ]


def _emails(folded: str) -> list[Span]:
    found = {m.span() for rx in _EMAIL_RES for m in rx.finditer(folded)}
    for m in _DOTTED_RE.finditer(folded):
        if _MAIL_AFTER_RE.match(folded, m.end()) or _MAIL_BEFORE_RE.search(
            folded, max(0, m.start() - 20), m.start()
        ):
            found.add(m.span())
    return [Span(a, b, "EPOSTA", 0.8, "rules") for a, b in sorted(found)]


def transcript(text: str) -> list[Span]:
    """Personal data in a speech transcript. Offsets index the input string."""
    folded = fold(text)
    return _numbers(folded) + _plates(folded) + _passports(folded) + _emails(folded)


def whole_company_names(text: str, spans: list[Span]) -> list[Span]:
    """Add a lower-case "limited şirketi" that the model left out of an organisation name."""
    folded = fold(text)
    out = []
    for s in spans:
        tail = _COMPANY_TAIL_RE.match(folded, s.end) if s.label == "KURUM" else None
        out.append(Span(s.start, tail.end(), s.label, s.score, s.source) if tail else s)
    return out
