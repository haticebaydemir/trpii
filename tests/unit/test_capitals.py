from __future__ import annotations

import pytest

from trpii.pipeline import _calm


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("BEN IŞIL İPEK, TEL 0532", "ben ışıl ipek, tel 0532"),
        ("Ben Işıl İpek", "Ben Işıl İpek"),
        ("SGK PRİMİM neden yatmadı acaba", "SGK PRİMİM neden yatmadı acaba"),
        ("AHMET YILMAZ", "AHMET YILMAZ"),
        ("0532 123 45 67", "0532 123 45 67"),
        ("", ""),
    ],
)
def test_calm(text: str, expected: str) -> None:
    assert _calm(text) == expected
