"""The placeholder format, e.g. ``[KISI_1]`` or ``[KISI_1_AD]``.

A person can be mentioned in several forms. They share a number and differ in the last part:

    [KISI_1]        the form seen first, usually the full name
    [KISI_1_AD]     given name(s)
    [KISI_1_SOYAD]  surname
    [KISI_1_TAM]    full name, when a shorter form was seen first
    [KISI_1_V2]     the same name in another spelling, e.g. in capitals

LLMs do not always copy a placeholder exactly, so parsing also accepts small changes:
``[kisi_1]``, ``[KİŞİ 1]``, ``[ KISI-1 ad ]``, ``[KISI\\_1]``. Small models also lose the brackets,
above all in JSON: ``"KISI_1"``. Without them only the exact form counts, in capitals and with
underscores.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from trpii.normalize.fold import fold

_L = "A-Za-zÇĞİÖŞÜçğıöşü"
_S = r"(?:[ -]|\\?_)"  # Markdown writes an underscore as "\_"
TOKEN_RE = re.compile(
    rf"\[\s{{0,2}}([{_L}]{{2,8}}(?:{_S}[{_L}]{{2,8}})?){_S}?([0-9]{{1,6}})"
    rf"(?:{_S}([Aa][Dd]|[Ss][Oo][Yy][Aa][Dd]|[Tt][Aa][Mm]|[Vv][0-9]{{1,3}}))?\s{{0,2}}\]"
)
_BARE = (
    r"(?<!\w)([A-Z]{2,8}(?:\\?_[A-Z]{2,8})?)\\?_([0-9]{1,6})"
    r"(?:\\?_(AD|SOYAD|TAM|V[0-9]{1,3}))?(?!\w|\\?_\w)"
)
# An unfinished tail that may still turn into a token. 38 = longest text TOKEN_RE allows
# between the brackets.
# A finished one is held too, until it is clear whether a suffix follows ("[KISI_1]'a").
SUFFIX = rf"['’]([{_L}]{{1,10}})(?![{_L}0-9]|\\?_)"
TOKEN_AND_SUFFIX_RE = re.compile(rf"(?:{TOKEN_RE.pattern}|{_BARE})(?:{SUFFIX})?")
ANY_TOKEN_RE = re.compile(rf"{TOKEN_RE.pattern}|{_BARE}")
# "[KISI_1_AD] [KISI_1_SOYAD]" is held as one, see Session._name_in_two.
_FIRST_NAME = r"\[[^\[\]]{3,34}(?<![Yy])[Aa][Dd]\s{0,2}\]"
OPEN_TAIL_RE = re.compile(
    rf"(?:{_FIRST_NAME}\s{{1,3}}\Z"
    rf"|(?:{_FIRST_NAME}\s{{1,3}})?\[(?:[^\[\]]{{0,38}}|[^\[\]]{{3,38}}\](?:['’][{_L}]{{0,10}})?)"
    rf"|(?<!\w)[A-Z][A-Z0-9_\\]{{0,34}}(?:['’][{_L}]{{0,10}})?)\Z"
)


class Key(NamedTuple):
    label: str
    number: int
    form: str = ""

    def __str__(self) -> str:
        return f"[{self.label}_{self.number}{'_' if self.form else ''}{self.form}]"


def key_of(match: re.Match[str]) -> Key:
    """The placeholder in a match of any pattern above."""
    label, number, form = match.group(1, 2, 3) if match.group(1) else match.group(4, 5, 6)
    label = re.sub(r"[ -]|\\?_", "_", fold(label).upper())
    return Key(label, int(number), (form or "").upper())


def suffix_of(match: re.Match[str]) -> str | None:
    """The suffix in a match of TOKEN_AND_SUFFIX_RE, without its apostrophe."""
    return match.group(7)
