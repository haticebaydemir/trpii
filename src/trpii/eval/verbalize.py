"""Rewrite a text the way a person would read it aloud, keeping track of the entities.

"0532 123 45 67" -> "sıfır beş yüz otuz iki yüz yirmi üç kırk beş altmış yedi"
"""

from __future__ import annotations

import random
import re
from collections.abc import Callable
from typing import Any

_UNITS = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
_MONTHS = [
    "ocak", "şubat", "mart", "nisan", "mayıs", "haziran", "temmuz", "ağustos", "eylül",
    "ekim", "kasım", "aralık",
]  # fmt: skip
_ORDINALS = [
    "birinci", "ikinci", "üçüncü", "dördüncü", "beşinci", "altıncı", "yedinci", "sekizinci",
    "dokuzuncu",
]  # fmt: skip
_LETTERS = {
    "b": "be", "c": "ce", "ç": "çe", "d": "de", "f": "fe", "g": "ge", "h": "he", "j": "je",
    "k": "ke", "l": "le", "m": "me", "n": "ne", "p": "pe", "r": "re", "s": "se", "ş": "şe",
    "t": "te", "v": "ve", "y": "ye", "z": "ze", "x": "iks", "q": "kû", "w": "dabılyu",
}  # fmt: skip
_ABBREVIATIONS = [
    (r"\bmah\b\.?", "mahallesi"), (r"\b(?:sok|sk)\b\.?", "sokak"), (r"\bcad\b\.?", "caddesi"),
    (r"\bbl?v\b\.?", "bulvarı"), (r"\bno\b\s*[.:]?\s*(?=\d)", "numara "),
    (r"\bd\s*:\s*(?=\d)", "daire "), (r"\bkat\s*:\s*(?=\d)", "kat "),
    (r"\bltd\b\.?\s*şti\b\.?", "limited şirketi"), (r"\ba\.\s*ş\.", "anonim şirketi"),
    (r"\btl\b", "lira"), (r"\bdr\.", "doktor"), (r"\bav\.", "avukat"),
]  # fmt: skip

Span = dict[str, Any]


def cardinal(n: int) -> str:
    if n == 0:
        return _UNITS[0]
    out = []
    for size, name in ((1_000_000, "milyon"), (1000, "bin"), (100, "yüz")):
        count, n = divmod(n, size)
        if count:
            out += [] if count == 1 and size < 1_000_000 else [cardinal(count)]
            out.append(name)
    out += [w for w in (_TENS[n // 10], _UNITS[n % 10] if n % 10 else "") if w]
    return " ".join(out)


def read_digits(digits: str, sizes: list[int]) -> str:
    """Read digits in groups; zeros at the start of a group are said one by one."""
    out, i, k = [], 0, 0
    while i < len(digits):
        group = digits[i : i + sizes[k % len(sizes)]]
        i, k = i + len(group), k + 1
        rest = group.lstrip("0")
        out += ["sıfır"] * (len(group) - len(rest)) + ([cardinal(int(rest))] if rest else [])
    return " ".join(out)


def _only_digits(value: str) -> str:
    return "".join(c for c in value if c.isdigit())


def _phone(value: str, rng: random.Random) -> str:
    digits = _only_digits(value)
    prefix = ""
    if value.lstrip().startswith("+"):
        prefix, digits = "artı doksan ", digits[2:]
    elif digits.startswith("0090"):
        prefix, digits = "sıfır sıfır doksan ", digits[4:]
    elif digits.startswith("0"):
        prefix, digits = "sıfır ", digits[1:]
    return prefix + read_digits(digits, rng.choice([[3, 3, 2, 2], [3, 3, 2, 2], [3, 2, 2, 3]]))


def _long(value: str, rng: random.Random) -> str:
    return read_digits(_only_digits(value), rng.choice([[3, 3, 3, 2], [2], [3, 2], [1]]))


def _card(value: str, rng: random.Random) -> str:
    return read_digits(_only_digits(value), [2])


def _iban(value: str, rng: random.Random) -> str:
    return "te re " + read_digits(_only_digits(value), rng.choice([[2], [2], [2, 1, 1]]))


def _email(value: str, rng: random.Random) -> str:
    local, _, domain = value.partition("@")
    local = local.replace(".", " nokta ").replace("_", " alt çizgi ").replace("-", " tire ")
    local = re.sub(r"\d+", lambda m: f" {_number(m.group(), rng)} ", local)
    return " ".join(f"{local} et {domain.replace('.', ' nokta ')}".split())


def _plate(value: str, rng: random.Random) -> str:
    m = re.fullmatch(r"\s*(\d\d)\s*([^\W\d]+)\s*(\d+)\s*", value)
    if m is None:
        return value
    letters = " ".join(_LETTERS.get(c, c) for c in m[2].replace("I", "ı").lower())
    return f"{read_digits(m[1], [2])} {letters} {_number(m[3], rng)}"


def _date(value: str, rng: random.Random) -> str:
    parts = re.findall(r"\d+|[^\W\d]+", value)
    if len(parts) != 3:
        return value
    if len(parts[0]) == 4:
        parts.reverse()
    month = _MONTHS[int(parts[1]) - 1] if parts[1].isdigit() else parts[1]
    return f"{cardinal(int(parts[0]))} {month} {cardinal(int(parts[2]))}"


def _passport(value: str, rng: random.Random) -> str:
    letter = value[0].lower()
    return f"{_LETTERS.get(letter, letter)} {read_digits(value[1:], [2])}"


def _ip(value: str, rng: random.Random) -> str:
    return " nokta ".join(cardinal(int(p)) for p in value.split(".")) if "." in value else value


def _number(digits: str, rng: random.Random) -> str:
    if len(digits) > 4 or digits.startswith("0"):
        return read_digits(digits, rng.choice([[3], [2]]))
    return cardinal(int(digits))


def _plain(text: str, rng: random.Random) -> str:
    """Everything that is not an entity: money, times, versions, order numbers."""
    text = re.sub(r"\b([1-9])\.(?=\s+[A-ZÇĞİÖŞÜ])", lambda m: _ORDINALS[int(m[1]) - 1], text)
    text = re.sub(r"[:;]-?[)(]", "", text)
    for pattern, full in _ABBREVIATIONS:
        text = re.sub(pattern, full, text, flags=re.IGNORECASE)
    text = re.sub(r"\d{1,3}(?:\.\d{3})+", lambda m: cardinal(int(m.group().replace(".", ""))), text)
    text = re.sub(r"(\d),(\d)", r"\1 virgül \2", text)
    text = re.sub(r"(?<=\d)\.(?=\d)", " nokta ", text)
    text = re.sub(r"(?<=\d)[:/](?=\d)", " ", text)
    text = re.sub(r"(?<=[\w])[-/_](?=\d)|(?<=\d)[-/_](?=\w)", " ", text)
    text = re.sub(r"(?<=[^\W\d])(?=\d)|(?<=\d)(?=[^\W\d])", " ", text)
    return re.sub(r"\d+", lambda m: _number(m.group(), rng), text)


_READERS: dict[str, Callable[[str, random.Random], str]] = {
    "TELEFON": _phone, "TCKN": _long, "VKN": _long, "KART": _card, "IBAN": _iban,
    "EPOSTA": _email, "PLAKA": _plate, "DOGUM_TARIHI": _date, "PASAPORT": _passport, "IP": _ip,
}  # fmt: skip


def verbalize(text: str, spans: list[Span], rng: random.Random) -> tuple[str, list[Span]]:
    """The spoken text and the entities in it, as character offsets."""
    out, new, pos, length = [], [], 0, 0

    def add(piece: str) -> None:
        nonlocal length
        out.append(piece)
        length += len(piece)

    for s in sorted(spans, key=lambda s: s["start"]):
        add(_plain(text[pos : s["start"]], rng))
        value = _READERS.get(s["label"], _plain)(text[s["start"] : s["end"]], rng)
        start = length
        add(value)
        new.append({"start": start, "end": length, "label": s["label"]})
        pos = s["end"]
    add(_plain(text[pos:], rng))
    return "".join(out), new
