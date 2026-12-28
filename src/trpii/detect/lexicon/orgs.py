"""Find well-known Turkish organisations by name.

The model learns what an organisation looks like, but can miss short brand names such as
"Akbank" or "TEB". Banks, carriers, operators and national public systems are small closed
sets, so they are listed here. Only names that are hard to confuse with ordinary words are
included: "Garanti" and "Ziraat" on their own are left to the model.
"""

from __future__ import annotations

import re

from trpii.normalize.fold import SUFFIX, fold
from trpii.types import Span

# Matched in any letter case, with or without Turkish letters and with or without the space.
_NAMES = """
Akbank | Albaraka Türk | Alternatif Bank | Anadolubank | Burgan Bank | DenizBank | Emlak Katılım
Enpara | Fibabanka | Finansbank | Garanti BBVA | Garanti Bankası | Halkbank | Halk Bankası | HSBC
ING Bank | İş Bankası | Türkiye İş Bankası | Kuveyt Türk | Odeabank | QNB | QNB Finansbank
Şekerbank | Türk Ekonomi Bankası | Türkiye Finans | VakıfBank | Vakıflar Bankası | Vakıf Katılım
Yapı Kredi | Yapı Kredi Bankası | Ziraat Bankası | Ziraat Katılım
Turkcell | Türk Telekom | Vodafone
Aras Kargo | MNG Kargo | PTT | PTT Kargo | Sürat Kargo | Yurtiçi Kargo
BDDK | Danıştay | e-Devlet | e-Nabız | MHRS | SGK | TÜİK | UYAP | Yargıtay
"""
# Too short for that: only as written here, and no suffix without an apostrophe.
_EXACT = ("ING", "TEB")

# "Vodafone Park", "Akbank Sanat": a venue, not the organisation.
_NOT_VENUE = r"(?!\s(?:park|arena|stad|sanat|cad|sok|bulvar))"


def _pattern(name: str) -> str:
    return re.escape(fold(name)).replace(r"\ ", " ?").replace(r"\-", "-?")


_names = sorted({n.strip() for n in re.split(r"[|\n]", _NAMES) if n.strip()}, key=len, reverse=True)
_ANY_CASE = re.compile(
    rf"(?<![\w'’])({'|'.join(map(_pattern, _names))})(?={SUFFIX}?(?!\w)){_NOT_VENUE}"
)
_AS_WRITTEN = re.compile(rf"(?<![\w'’])({'|'.join(_EXACT)})(?!\w)")


def known_orgs(text: str) -> list[Span]:
    found = [*_ANY_CASE.finditer(fold(text)), *_AS_WRITTEN.finditer(text)]
    return [Span(m.start(1), m.end(1), "KURUM", 0.95, "lexicon") for m in found]


def drop_suffixed(text: str, spans: list[Span], known: list[Span]) -> list[Span]:
    """Drop spans that are a known name plus a suffix: "halkbanktan" when "halkbank" is known."""
    end_of = {k.start: k.end for k in known}
    ending = re.compile(SUFFIX)
    return [
        s
        for s in spans
        if s.label != "KURUM"
        or s.start not in end_of
        or not ending.fullmatch(fold(text[end_of[s.start] : s.end]))
    ]
