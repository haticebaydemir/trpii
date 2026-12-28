"""The placeholder format, e.g. ``[KISI_1]``.

LLMs do not always copy a placeholder exactly, so parsing also accepts small changes:
``[kisi_1]``, ``[KİŞİ 1]``, ``[ KISI-1 ]``. Brackets are required.
"""

from __future__ import annotations

import re

_L = "A-Za-zÇĞİÖŞÜçğıöşü"
TOKEN_RE = re.compile(
    rf"\[\s{{0,2}}([{_L}]{{2,8}}(?:[ _-][{_L}]{{2,8}})?)[ _-]?([0-9]{{1,6}})\s{{0,2}}\]"
)
# An unfinished tail that may still turn into a token. 28 = longest text TOKEN_RE allows
# between the brackets.
OPEN_TAIL_RE = re.compile(r"\[[^\[\]]{0,28}\Z")

_ASCII = str.maketrans("ÇĞİÖŞÜ", "CGIOSU")

Key = tuple[str, int]


def make(label: str, number: int) -> str:
    return f"[{label}_{number}]"


def key_of(match: re.Match[str]) -> Key:
    label = match.group(1).upper().translate(_ASCII)
    return re.sub(r"[ -]", "_", label), int(match.group(2))
