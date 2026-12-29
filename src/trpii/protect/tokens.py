"""The placeholder format, e.g. ``[KISI_1]`` or ``[KISI_1_AD]``.

A person can be mentioned in several forms. They share a number and differ in the last part:

    [KISI_1]        the form seen first, usually the full name
    [KISI_1_AD]     given name(s)
    [KISI_1_SOYAD]  surname
    [KISI_1_TAM]    full name, when a shorter form was seen first
    [KISI_1_V2]     the same name in another spelling, e.g. in capitals

LLMs do not always copy a placeholder exactly, so parsing also accepts small changes:
``[kisi_1]``, ``[KİŞİ 1]``, ``[ KISI-1 ad ]``. Brackets are required.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from trpii.normalize.fold import fold

_L = "A-Za-zÇĞİÖŞÜçğıöşü"
TOKEN_RE = re.compile(
    rf"\[\s{{0,2}}([{_L}]{{2,8}}(?:[ _-][{_L}]{{2,8}})?)[ _-]?([0-9]{{1,6}})"
    r"(?:[ _-]([Aa][Dd]|[Ss][Oo][Yy][Aa][Dd]|[Tt][Aa][Mm]|[Vv][0-9]{1,3}))?\s{0,2}\]"
)
# An unfinished tail that may still turn into a token. 34 = longest text TOKEN_RE allows
# between the brackets.
# A finished one is held too, until it is clear whether a suffix follows ("[KISI_1]'a").
SUFFIX = rf"['’]([{_L}]{{1,10}})(?![{_L}0-9])"
TOKEN_AND_SUFFIX_RE = re.compile(rf"{TOKEN_RE.pattern}(?:{SUFFIX})?")
OPEN_TAIL_RE = re.compile(rf"\[(?:[^\[\]]{{0,34}}|[^\[\]]{{3,34}}\](?:['’][{_L}]{{0,10}})?)\Z")


class Key(NamedTuple):
    label: str
    number: int
    form: str = ""

    def __str__(self) -> str:
        return f"[{self.label}_{self.number}{'_' if self.form else ''}{self.form}]"


def key_of(match: re.Match[str]) -> Key:
    label = re.sub(r"[ -]", "_", fold(match.group(1)).upper())
    return Key(label, int(match.group(2)), (match.group(3) or "").upper())
