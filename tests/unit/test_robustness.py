from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from trpii.eval import robustness
from trpii.types import Span

TEXT = "Merhaba, ben İpek Işık; telefonum 0532 123 45 67."
ITEM: dict[str, Any] = {
    "id": "1",
    "text": TEXT,
    "spans": [
        {"start": 13, "end": 22, "label": "KISI", "attrs": {}},
        {"start": 34, "end": 48, "label": "TELEFON", "attrs": {}},
    ],
}


def values(name: str) -> list[str]:
    item = robustness.changed(ITEM, name)
    return [item["text"][s["start"] : s["end"]] for s in item["spans"]]


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("değişiklik yok", ["İpek Işık", "0532 123 45 67"]),
        ("küçük harf", ["ipek ışık", "0532 123 45 67"]),
        ("BÜYÜK HARF", ["İPEK IŞIK", "0532 123 45 67"]),
        ("Türkçe karaktersiz", ["Ipek Isik", "0532 123 45 67"]),
        ("küçük harf ve Türkçe karaktersiz", ["ipek isik", "0532 123 45 67"]),
        ("noktalama yok", ["İpek Işık", "0532 123 45 67"]),
    ],
)
def test_changed(name: str, expected: list[str]) -> None:
    assert values(name) == expected


@pytest.mark.parametrize("name", robustness.CHANGES)
def test_digits_and_spans_survive(name: str) -> None:
    for i in range(30):
        item = robustness.changed({**ITEM, "id": str(i)}, name)
        [person, phone] = [item["text"][s["start"] : s["end"]] for s in item["spans"]]
        assert "".join(c for c in phone if c.isdigit()) == "05321234567"
        assert abs(sum(c.isalpha() for c in person) - 8) <= 2


def test_number_format() -> None:
    seen = {
        robustness.changed({**ITEM, "id": str(i)}, "numarada farklı ayraç")["text"]
        for i in range(20)
    }
    assert len(seen) > 5


def test_row() -> None:
    result = robustness.row(lambda _: [Span(13, 22, "KISI", 1.0, "test")], [ITEM])
    assert result[:5] == ["0.500", "1.000", "0.000", "0.000", "0.000"]
    assert result[5] == "1.000"


def test_main(tmp_path: Path) -> None:
    gold, out, problems = tmp_path / "gold.jsonl", tmp_path / "o.md", tmp_path / "p.jsonl"
    gold.write_text(json.dumps(ITEM, ensure_ascii=False), encoding="utf-8")
    assert robustness.main([str(gold), "--out", str(out), "--problems", str(problems)]) == 0
    assert out.read_text(encoding="utf-8").count("\n") == 2 + len(robustness.CHANGES)
    assert "İpek Işık" in problems.read_text(encoding="utf-8")
