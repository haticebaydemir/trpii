"""Checksum validators for Turkish structured identifiers."""

from __future__ import annotations


def _digits(value: str) -> str:
    return "".join(c for c in value if c.isdigit())


def is_valid_vkn(value: str) -> bool:
    """Vergi Kimlik No (10 digits) — GİB checksum."""
    v = _digits(value)
    if len(v) != 10 or len(v) != len(value.replace(" ", "")):
        return False
    total = 0
    for i in range(9):
        tmp = (int(v[i]) + 9 - i) % 10
        tmp2 = (tmp * 2 ** (9 - i)) % 9
        if tmp != 0 and tmp2 == 0:
            tmp2 = 9
        total += tmp2
    return (10 - total % 10) % 10 == int(v[9])


def iban_check_digits(country: str, bban: str) -> str:
    """ISO 13616 check digits for `country` + `bban`."""
    rearranged = bban + country + "00"
    numeric = "".join(str(int(c, 36)) for c in rearranged)
    return f"{98 - int(numeric) % 97:02d}"


def is_valid_iban(value: str) -> bool:
    """Turkish IBAN: TR + 24 digits, mod-97 == 1. Spaces allowed."""
    v = value.replace(" ", "").upper()
    if len(v) != 26 or not v.startswith("TR") or not v[2:].isdigit():
        return False
    numeric = "".join(str(int(c, 36)) for c in v[4:] + v[:4])
    return int(numeric) % 97 == 1


def luhn_ok(value: str) -> bool:
    v = _digits(value)
    if not 12 <= len(v) <= 19:
        return False
    total = 0
    for i, c in enumerate(reversed(v)):
        d = int(c)
        if i % 2 == 1:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0
