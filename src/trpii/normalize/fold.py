"""Case- and accent-insensitive matching for Turkish, without moving any character."""

from __future__ import annotations

_FOLD = str.maketrans("çğıöşüâîûêÇĞİIÖŞÜÂÎÛÊ", "cgiosuaiuecgiiosuaiue")

# Common case and possessive endings, for words written without an apostrophe
# ("akbanktan", "altmış yediden"). Matches folded text.
SUFFIX = r"(?:n?[iu]n|[ny]?[aeiu]|[dt][ae]n?|l[ae]|yl[ae])"


def fold(text: str) -> str:
    """Lower-case and drop Turkish marks. Keeps the length, so offsets stay valid."""
    return text.translate(_FOLD).lower()
