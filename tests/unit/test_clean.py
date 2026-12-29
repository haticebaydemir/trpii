from __future__ import annotations

import unicodedata
from itertools import pairwise

import pytest
from hypothesis import given
from hypothesis import strategies as st

from trpii import Session
from trpii.normalize.clean import Clean


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("düz metin", "düz metin"),
        ("0532\u00a0123\u200b45\u00ad67", "0532 1234567"),
        (unicodedata.normalize("NFD", "Işık İpek Şöğüç"), "Işık İpek Şöğüç"),
        ("０５３２", "0532"),
        ("0532–123", "0532-123"),
    ],
)
def test_clean(text: str, expected: str) -> None:
    clean = Clean(text)
    assert clean.text == expected
    if text:
        assert clean.original(0, len(clean.text)) == (0, len(text))


def test_original_offsets() -> None:
    text = "a\u200bb\u00adc"
    clean = Clean(text)
    assert [clean.original(i, i + 1) for i in range(3)] == [(0, 1), (2, 3), (4, 5)]
    assert clean.original(0, 2) == (0, 3)


@given(st.text(alphabet="aş \u0301\u0327\u00ad\u200b\u00a0１5-–😊", max_size=30))
def test_offsets_are_valid(text: str) -> None:
    clean = Clean(text)
    places = [clean.original(i, i + 1) for i in range(len(clean.text))]
    assert all(0 <= a < b <= len(text) for a, b in places)
    assert all(x[1] <= y[0] for x, y in pairwise(places))


@pytest.mark.parametrize(
    "value",
    [
        "0532\u00a0123\u00a045\u00a067",
        "05\u200b32 1\u00ad23 45 67",
        "0532-1234567",
        "0532 - 123 - 45 - 67",
        "053 212 345 67",
        "0532–123–45–67",
        "TR33-0006-1005-1978-6457-8413-26",
        "100 - 000 - 001 - 46",
        "100.000.001.46",
    ],
)
def test_masked_and_restored(value: str) -> None:
    session = Session()
    text = f"Bilgi: {value} olarak kayıtlı."
    masked = session.mask(text)
    assert not any(c.isdigit() for c in masked.replace("_1]", ""))
    assert session.restore(masked) == text


@pytest.mark.parametrize(
    "text",
    ["Tarih 12.03.2024 - 15.03.2024", "Skor 3-1, 2-2 ve 10-9", "Bütçe 1.250.000 - 2.500.000 TL"],
)
def test_other_numbers_stay(text: str) -> None:
    assert Session().mask(text) == text
