"""Who wrote a masked text, if the text says so: "ben [KISI_2]", or a name after the last sentence.

With names an LLM often sees by itself whom to answer. With placeholders it is easily misled, so
the instructions tell it (see data/answers.md).
"""

from __future__ import annotations

import re

_TOKEN = r"(\[KISI_(\d+)(?:_[A-Z0-9]+)?\])"
# "ben [KISI_1]'i aradım", "ben [KISI_1] ile görüştüm" are about somebody else.
_OTHER = r"(?!['’]|\s+(?:ile|için|hakkında|adına|gibi|kadar|bey|hanım|hoca|abi|abla)\w*\b)"
_INTRODUCED = [
    re.compile(rf"\bben[\s:,]{{1,3}}{_TOKEN}{_OTHER}", re.IGNORECASE),
    re.compile(rf"\b(?:adım|ismim)[\s:,]{{1,3}}{_TOKEN}", re.IGNORECASE),
    re.compile(rf"{_TOKEN}\s{{1,3}}ben(?=\s*(?:[,.;!?\n]|\Z))", re.IGNORECASE),
]
_SIGNED = re.compile(
    rf"(?:[.!?\n]|\b(?:saygılarımla|teşekkürler|teşekkür ederim|sevgiler|selamlar)\b,?)\s{{0,5}}"
    rf"{_TOKEN}[\s.]{{0,20}}\Z",
    re.IGNORECASE,
)


def writer_of(masked: str) -> str | None:
    """The placeholder of the writer. None if the text does not say it, or names two people."""
    found = [m for pattern in _INTRODUCED for m in pattern.finditer(masked)]
    if signed := _SIGNED.search(masked, max(0, len(masked) - 300)):
        found.append(signed)
    return found[0][1] if len({m[2] for m in found}) == 1 else None
