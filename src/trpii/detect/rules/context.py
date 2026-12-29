"""Numbers and names that the text itself announces.

The checksum rules skip "TC kimlik numaram 12345678901", because the number is not valid. The
person still gave it as an identity number: a mistyped or partly wrong one must be masked too.
Here the words before a value decide, not the value. Also found:

- telephone numbers of other countries, and Turkish ones with a digit too many,
- numbers with unusual separators: "0532-1234567", "100 - 000 - 001 - 46",
- a postal code after "posta kodu",
- names and e-mail addresses spelled letter by letter: "K-A-Y-A", "A-L-İ nokta C-A-N et ...".
"""

from __future__ import annotations

import re
from collections.abc import Iterator

from trpii.detect.rules.checksums import luhn_ok
from trpii.detect.rules.tckn import is_valid_tckn
from trpii.normalize.fold import fold
from trpii.types import Span

_START, _END = r"(?<![\w.,/\-+])", r"(?![\w/\-]|[.,]\d)"

# A number of something else, said right before it: "kimlik ... sipariş no 12345678901".
_OTHER_RE = re.compile(
    r"(?:siparis|abone|takip|fatura|protokol|sicil|police|esas|dosya|talep|basvuru|urun|seri|model"
    r"|referans|kargo|gonderi|musteri|(?<!posta )kod|islem|bilet|rezervasyon)\w*"
    r"(?: ?(?:no|num)\w*\.?)?(?: d[ae])?[ :.]*\Z"
)
# label, what announces it, the shape of the number
_ANNOUNCED = [
    (
        "TCKN",
        # "T.C." has to stand right before the number: "T.C. Sağlık Bakanlığı, evrak ..." is no clue
        re.compile(
            r"(?<![a-z])t\.? ?c\.?(?:'\w+)?(?: ?(?:no|num)\w*)?(?: d[ae])?[ :.=]*\Z"
            r"|tckn|kimlik|(?:sigorta|sgk|uye)\w* (?:no|num)"
        ),
        re.compile(rf"{_START}\d{{3}}[ \-]?\d{{3}}[ \-]?\d{{3}}[ \-]?\d{{2}}{_END}"),
    ),
    (
        "VKN",
        re.compile(r"vkn|vergi (?:kimlik|no|num)"),
        re.compile(rf"{_START}\d{{3}}[ \-]?\d{{3}}[ \-]?\d{{4}}{_END}"),
    ),
    (
        "KART",
        re.compile(r"kart"),
        re.compile(rf"{_START}\d{{4}}([ \-]?)\d{{4}}\1\d{{4}}\1\d{{4}}{_END}"),
    ),
    (
        "TELEFON",
        re.compile(r"telefon|whatsapp|gsm|(?<!\w)(?:tel|cep|hat)(?!\w)"),
        re.compile(rf"{_START}0?5\d\d(?:[ ./\-()]{{0,3}}\d){{6,8}}{_END}"),
    ),
    (
        "PASAPORT",
        re.compile(r"pasaport"),
        re.compile(rf"{_START}[a-z]{{0,2}} ?\d{{7,10}}{_END}"),
    ),
    ("ADRES", re.compile(r"posta kod"), re.compile(rf"{_START}\d{{5}}{_END}")),
]
_REACH = 40  # how far before the number the announcement may stand

# These need no announcement.
_ALWAYS = [
    ("IBAN", re.compile(rf"{_START}tr ?\d\d(?: ?\d{{4}}){{5}} ?\d\d{_END}")),
    ("TELEFON", re.compile(r"(?<![\w+])\+[1-9]\d{0,2}(?:[ .\-/()]{0,2}\d){6,12}(?![\w/]|[.,]\d)")),
]

# "+1.250.000 TL" is an amount
_AMOUNT_RE = re.compile(
    r"\+\d{1,3}(?:\.\d{3}){1,2}(?!\.?\d)|\+[\d.]+(?:,\d+)? ?(?:tl|lira|euro|dolar)"
)
_DATE_START_RE = re.compile(
    r"\d{1,2}([./\-])\d{1,2}\1(?:19|20)\d\d(?!\d)|(?:19|20)\d\d-\d\d-\d\d(?!\d)"
)

_CHAIN_RE = re.compile(rf"{_START}(?:tr[ .\-]{{0,3}})?\d+(?:[ .\-/]{{1,3}}\d+)+{_END}")


# What a number can be when the words after it say so: "... numaralı kredi kartım".
_AFTER_RE = re.compile(r"['\w]* ?(?:numara\w*|nolu|no'?lu)? ?(?:\w+ )?(kart|vergi)")
_OTHER_AFTER_RE = re.compile(
    r"['\w]* ?(?:numara\w*|nolu|no'?lu) (?:siparis|takip|abone|fatura|kargo)"
)
_PHONE_NEAR_RE = re.compile(
    r"telefon|whatsapp|gsm|numara|ulas|iletisim|arayan|arayin|(?<!\w)(?:tel|cep|hat)"
)
_PHONE_RE = re.compile(r"(0090|90|0)?(5\d{9}|[2-4][1-9]\d{8})")


def _is_phone(digits: str, near: str) -> bool:
    m = _PHONE_RE.fullmatch(digits)
    if m is None:
        return False
    if m[1]:  # dialled with 0 or 90; "90" and an area code may also be the start of any number
        return m[1] != "90" or m[2][0] == "5"
    return m[2][0] == "5" and _PHONE_NEAR_RE.search(near) is not None


def _separated(folded: str) -> Iterator[Span]:
    """Digits in groups that the usual patterns do not know."""
    for m in _CHAIN_RE.finditer(folded):
        digits = re.sub(r"\D", "", m.group())
        before = folded[max(0, m.start() - _REACH) : m.start()]
        after = folded[m.end() : m.end() + _REACH]
        if _OTHER_RE.search(before) or _OTHER_AFTER_RE.match(after):
            continue
        if _DATE_START_RE.match(m.group()):  # "05.12.2026 100 TL"
            continue
        said = _AFTER_RE.match(after)
        label = None
        if m.group().startswith("tr"):
            label = "IBAN" if len(digits) == 24 else None
        elif len(digits) == 11 and is_valid_tckn(digits):
            label = "TCKN"
        elif len(digits) == 16 and digits[0] in "34569" and (luhn_ok(digits) or said):
            label = "KART"
        elif len(digits) == 10 and said and said[1] == "vergi":
            label = "VKN"
        elif _is_phone(digits, before + " " + after):
            label = "TELEFON"
        else:
            sizes = {"TCKN": 11, "VKN": 10, "KART": 16, "TELEFON": 10}
            for name, clue, _ in _ANNOUNCED:
                if sizes.get(name) == len(digits) and clue.search(before):
                    label = None if name == "TELEFON" and digits[0] != "5" else name
                    break
        if label:
            yield Span(m.start(), m.end(), label, 0.7, "rules")


_SPELLED = r"(?:[a-z]\-){1,}[a-z]|(?:[a-z]\.){2,}[a-z]?\.?"
_SPELLED_RE = re.compile(rf"(?<![\w.\-])(?:{_SPELLED})(?![\w\-]|\.\w)")
_SPELLED_EMAIL_RE = re.compile(
    rf"(?<![\w.\-])(?:(?:{_SPELLED}|\w+) (?:nokta|et|at|tire|alt cizgi) ){{0,8}}(?:{_SPELLED})"
    r"(?: (?:nokta|et|at|tire|alt cizgi) [\w\-]+(?:\.[a-z]+)*)+"
)
_EMPHASIS = {"evet", "hayir", "tamam", "lutfen", "himm"}


def _letters(match: str) -> str:
    return re.sub(r"[^a-z]", "", match)


def _spelled(folded: str) -> Iterator[Span]:
    for m in _SPELLED_EMAIL_RE.finditer(folded):
        yield Span(m.start(), m.end(), "EPOSTA", 0.8, "rules")
    previous: Span | None = None
    for m in _SPELLED_RE.finditer(folded):
        letters, hyphens = _letters(m.group()), "-" in m.group()
        # "M-R-I" and "K.V.K.K." are abbreviations. A short part counts after a long one:
        # "E-M-R-E C-A-N".
        follows = previous is not None and folded[previous.end : m.start()].strip(" ,") == ""
        if len(letters) < (4 if hyphens else 5) and not (follows and hyphens):
            continue
        if letters not in _EMPHASIS:
            previous = Span(m.start(), m.end(), "KISI", 0.8, "rules")
            yield previous


def announced(text: str) -> list[Span]:
    """Offsets index the input string."""
    folded = fold(text)
    out = [*_spelled(folded), *_separated(folded)]
    for label, rx in _ALWAYS:
        out += [
            Span(m.start(), m.end(), label, 0.8, "rules")
            for m in rx.finditer(folded)
            if not _AMOUNT_RE.match(folded, m.start())
        ]
    for label, clue, shape in _ANNOUNCED:
        for m in shape.finditer(folded):
            before = folded[max(0, m.start() - _REACH) : m.start()]
            if clue.search(before) and not _OTHER_RE.search(before):
                out.append(Span(m.start(), m.end(), label, 0.7, "rules"))
    return out
