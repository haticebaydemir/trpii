"""Numbers given piece by piece, over several messages.

    "Numaram 0532"   "aldım, devamı?"   "123"   "45 67"

No message holds a number that any other rule could know. Three signs are used:

- a message opens a number: "numaram 0532", "TC'm 123", "0532" alone. What follows is masked from
  then on, until the number is complete;
- a message asks for one or announces it: "TC kimlik numaranız nedir?", "numaram şöyle:". The next
  message with nothing but digits begins it;
- pieces that nobody announced, but that make a valid number together.

With the whole conversation at hand all pieces are found. Message by message, the pieces before
the first sign have already been sent.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from trpii.detect.rules.checksums import is_valid_iban, luhn_ok
from trpii.detect.rules.tckn import is_valid_tckn
from trpii.normalize.fold import fold
from trpii.types import Span

GAP = 3  # messages without a piece that may stand between two pieces
SOURCE = "split"

_NUMBER = r"\+?(?:tr ?)?\d(?:[ .\-/()]{0,3}\d)*"
_NUMBER_RE = re.compile(rf"(?<![\w.,/\-+]){_NUMBER}(?!\w|[.,/\-]\d)")
# A piece alone in its message, at most with a few words that only carry it along.
_FILLER = (
    r"(?:devam\w*|sonra\w*|ondan|ve|bir|de|da|son\w*|su|bu|kadar|tamam|evet|tabii?|numara\w*|hepsi|geri\w*"
    r"|kalan\w*|bas\w*|orta\w*|yaz\w*|lutfen|pardon|ilk|kismi|hane\w*|iste|simdi|dir|olacak|diye|gerisi)"
)
_ALONE_RE = re.compile(
    rf"[\s.,:;!'\"\-]*(?:{_FILLER}[\s.,:;!]+){{0,4}}({_NUMBER})(?:[\s.,:;!']+{_FILLER}){{0,4}}[\s.,:;!'\"\-]*"
)
_LAST_RE = re.compile(rf"(?<![\w.,/\-+])({_NUMBER})[\s.,:;!\-]*\Z")

_MOBILE = r"05[03-6]\d"
_NO = r"(?: ?(?:no|num)\w*)"
_TAIL = r"(?:[ ,]*(?:su|soyle|yaziyorum|basliyor|ilk (?:kismi|\w+ hanesi)|basi))?[ :,.=\-]*\Z"
_OTHER_RE = re.compile(
    r"(?:siparis|abone|takip|fatura|protokol|sicil|police|esas|dosya|talep|basvuru|urun|seri|model"
    r"|referans|kargo|gonderi|musteri|kod|islem|bilet|rezervasyon|oda|kapi|daire|sira|masa|koltuk"
    r"|dahili)\w*" + _NO + r"?" + _TAIL
)
# label, digits of a complete number, what announces it, how it may begin
_OPENINGS = [
    (
        "TCKN",
        11,
        re.compile(
            rf"(?<![a-z])(?:tckn\w*|(?:tc|t\.c\.?)(?:'?(?:m|si|miz|niz|n))?(?: kimli[kg]\w*)?{_NO}?"
            rf"|kimli[kg]\w*{_NO}){_TAIL}"
        ),
        re.compile(r"[1-9]\d*"),
    ),
    ("VKN", 10, re.compile(rf"(?:vkn\w*|vergi(?: kimlik)?{_NO}){_TAIL}"), re.compile(r"\d+")),
    ("KART", 16, re.compile(rf"kart\w*{_NO}{_TAIL}"), re.compile(r"[3-69]\d*")),
    ("KART", 16, re.compile(rf"kart(?:im|imiz)?{_TAIL}"), re.compile(r"[3-6]\d{3}")),
    ("IBAN", 24, re.compile(rf"iban\w*{_NO}?{_TAIL}"), re.compile(r"\d+")),
    (
        "TELEFON",
        10,
        re.compile(rf"(?:telefon|whatsapp|gsm|(?<!\w)(?:tel|cep|hat))\w*{_NO}?{_TAIL}"),
        re.compile(r"(?:0090|90|0)?5\d*"),
    ),
    ("TELEFON", 10, re.compile(rf"numara\w*{_TAIL}"), re.compile(r"(?:0090|0)5\d*")),
    (
        "TELEFON",
        10,
        re.compile(
            r"(?:telefon|whatsapp|gsm|numara|(?<!\w)(?:tel|cep))\w*(?:[ ,:]+[a-z]+){0,3}\W*\Z"
        ),
        re.compile(rf"{_MOBILE}\d*"),
    ),
]
# These say it without any announcement.
_PHONE_START_RE = re.compile(r"(?:0090|90|0)5[03-6]\d\d{0,6}")
# "Beni 0545'ten arayın": also in the middle of a message
_PREFIX_RE = re.compile(rf"(?<![\w.,/\-+])({_MOBILE})(?=$|[\s?!'\"]|[.,:;](?!\d))(?! ?\d)")
_CALL_RE = re.compile(r"numara|telefon|whatsapp|gsm|(?<!\w)(?:tel|cep|hat|ara|no)")

# Asked for or announced, with the digits in a later message.
_ASKED = [
    ("TCKN", 11, re.compile(r"(?<![a-z])t\.?c\.?(?![a-z])|tckn|kimlik (?:no|num)")),
    ("VKN", 10, re.compile(r"vkn|vergi (?:kimlik |no|num)")),
    ("KART", 16, re.compile(r"kart\w* (?:no|num)|kart\w*[^.?!]{0,20} (?:16|on alti) hane")),
    ("IBAN", 24, re.compile(r"(?<![a-z])iban|\Atr\W*\Z")),
    (
        "TELEFON",
        10,
        re.compile(
            r"(?:telefon|cep|gsm|iletisim|whatsapp|tel)\w*[^.?!]{0,15} (?:no|num)|ulasabil"
            r"|(?:telefon|cep)\w*\W*\Z"
        ),
    ),
]
_BEGINS = {
    "TCKN": r"[1-9]\d+",
    "VKN": r"\d{2,}",
    "KART": r"[3-69]\d{2,}",
    "IBAN": r"\d{2,}",
    "TELEFON": r"(?:0090|90|0)?[2-5]\d{2,}|05?",
}
_LAST_DIGITS_RE = re.compile(r"son (?:\w+ )?(?:hane|rakam|dort|4)")


@dataclass
class _Open:
    """A number that has begun: which pieces it has so far."""

    label: str
    size: int
    digits: str = ""
    pieces: list[int] = field(default_factory=list)  # message numbers
    gap: int = 0


def _digits(text: str) -> str:
    return re.sub(r"\D", "", text)


def _length(label: str, digits: str) -> int:
    """How many digits count: "0532" is three digits of a telephone number."""
    if label == "TELEFON":
        return len(re.sub(r"\A(?:0090|90|0)(?=[2-5])", "", digits))
    return len(digits)


def _opening(folded: str, alone: re.Match[str] | None) -> tuple[str, int, re.Match[str]] | None:
    """(label, size, match) when the message ends with the beginning of a number."""
    m = alone or _LAST_RE.search(folded, max(0, len(folded) - 80))
    if alone is None and (p := _PREFIX_RE.search(folded)):
        words = len(folded.split())
        if not _OTHER_RE.search(folded[max(0, p.start() - 60) : p.start()]) and (
            words <= 4 or _CALL_RE.search(folded)
        ):
            return "TELEFON", 10, p
    if m is None:
        return None
    digits, before = _digits(m[1]), folded[max(0, m.start(1) - 60) : m.start(1)]
    if _OTHER_RE.search(before) or _LAST_DIGITS_RE.search(before):
        return None
    if m[1].startswith("tr"):
        sure = alone or len(digits) > 1 or re.search(r"iban", before)
        return ("IBAN", 24, m) if sure and len(digits) < 24 else None
    if alone and _PHONE_START_RE.fullmatch(digits):
        return "TELEFON", 10, m
    for label, size, clue, shape in _OPENINGS:
        if clue.search(before) and shape.fullmatch(digits):
            enough = len(digits) > 1 and _length(label, digits) < size  # "telefonum 05"
            return (label, size, m) if enough else None
    return None


def _asked(folded: str) -> tuple[str, int] | None:
    if _LAST_DIGITS_RE.search(folded):
        return None
    last = max(
        ((m.start(), label, size) for label, size, rx in _ASKED for m in rx.finditer(folded)),
        default=None,
    )
    return last[1:] if last else None


def _complete(pieces: str) -> str | None:
    """The type of number that the joined pieces make, if they make a valid one."""
    digits = _digits(pieces)
    if pieces.startswith("tr"):
        return "IBAN" if len(digits) == 24 and is_valid_iban("TR" + digits) else None
    if re.fullmatch(r"(?:0090|90|0)5\d{9}", digits):
        return "TELEFON"
    if len(digits) == 11 and is_valid_tckn(digits):
        return "TCKN"
    if len(digits) == 16 and digits[0] in "34569" and luhn_ok(digits):
        return "KART"
    return None


def split_numbers(texts: Sequence[str]) -> list[list[Span]]:
    """The pieces in every message. Offsets index the message."""
    out: list[list[Span]] = [[] for _ in texts]
    found: list[tuple[str, str, int, int]] = []  # label, digits, first and last message
    current: _Open | None = None
    loose: list[tuple[int, re.Match[str]]] = []  # pieces that nobody announced
    asked: tuple[str, int] | None = None
    waited = 0

    def add(i: int, m: re.Match[str], label: str) -> None:
        span = Span(m.start(1), m.end(1), label, 0.6, SOURCE)
        if span not in out[i]:
            out[i].append(span)

    def close() -> None:
        nonlocal current
        if current is not None:
            found.append((current.label, current.digits, current.pieces[0], current.pieces[-1]))
        current = None

    folded = [fold(t) for t in texts]
    for i, text in enumerate(folded):
        alone = _ALONE_RE.fullmatch(text) if len(text) < 120 else None
        digits = _digits(alone[1]) if alone else ""
        # "0541", "pardon 0542": the number begins again
        again = current is not None and re.fullmatch(_MOBILE, digits) and len(current.digits) == 4
        if current is not None and alone and not again:
            joined = current.digits + digits
            if _length(current.label, joined) <= current.size:
                add(i, alone, current.label)
                current.digits, current.gap = joined, 0
                current.pieces.append(i)
                if _length(current.label, joined) == current.size:
                    close()
                loose = []
                continue
        opening = _opening(text, alone)
        if opening is None and alone and asked:
            begins = re.fullmatch(_BEGINS[asked[0]], digits)
            if begins and _length(asked[0], digits) <= asked[1]:
                opening = (*asked, alone)
        if alone is None:
            question = _asked(text)
            waited += 1
            if question or "?" in text or waited > GAP:  # another question ends the wait
                asked, waited = question, 0
        elif opening is not None:
            asked = None
        if opening is not None:
            close()
            label, size, m = opening
            add(i, m, label)
            current = _Open(label, size, _digits(m[1]), [i])
            if _length(label, current.digits) >= size:
                close()
        elif current is not None:
            current.gap += 1
            if current.gap > GAP:
                close()
        if alone is None:
            if loose and i - loose[-1][0] > GAP:
                loose = []
            continue
        loose.append((i, alone))
        for first in range(len(loose) - 1):
            parts = loose[first:]
            joined = "".join(m[1] for _, m in parts)
            if label_ := _complete(joined):
                for j, m in parts:
                    out[j] = [s for s in out[j] if s.start != m.start(1)]
                    add(j, m, label_)
                found.append((label_, _digits(joined), parts[0][0], i))
                loose, current = [], None
                break
    close()

    # "0532'yi aldım, devamı?": the other side repeats a piece.
    for label, digits, first, last in found:
        for i in range(first, min(len(texts), last + GAP + 1)):
            for m in _NUMBER_RE.finditer(folded[i]):
                piece = _digits(m.group())
                # "123" may be any amount; "0532" and longer pieces are hardly a coincidence
                if len(piece) < (3 if digits.startswith(piece) else 4) or piece not in digits:
                    continue
                if all(m.end() <= s.start or s.end <= m.start() for s in out[i]):
                    out[i].append(Span(m.start(), m.end(), label, 0.6, SOURCE))
    return out
