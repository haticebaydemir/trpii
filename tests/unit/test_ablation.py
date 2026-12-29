from __future__ import annotations

import json
from pathlib import Path

import pytest

from trpii.eval import ablation
from trpii.types import Span

TEXT = "Ben Ayşe, mailim a@b.com"
GOLD = {
    "id": "1",
    "text": TEXT,
    "spans": [
        {"start": 4, "end": 8, "label": "KISI", "attrs": {}},
        {"start": 17, "end": 24, "label": "EPOSTA", "attrs": {}},
    ],
}


def test_cell() -> None:
    assert ablation.cell([0.5]) == "0.500"
    assert ablation.cell([0.9, 1.0]) == "0.950 ± 0.071"


def test_score() -> None:
    f1, masked, leak = ablation.score(lambda _: [Span(17, 24, "EPOSTA", 1.0, "test")], [GOLD])
    assert f1 == pytest.approx(2 / 3)
    assert masked == pytest.approx(7 / 11)
    assert leak == 1


def test_main(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    both = [Span(4, 8, "KISI", 1.0, "test"), Span(17, 24, "EPOSTA", 1.0, "test")]
    found = {"good": both, "bad": both[1:]}
    monkeypatch.setattr(
        ablation, "WITH_MODEL", {ablation.FULL: lambda path: lambda _text: found[path]}
    )
    gold, out = tmp_path / "gold.jsonl", tmp_path / "out.md"
    gold.write_text(json.dumps(GOLD, ensure_ascii=False) + "\n", encoding="utf-8")
    assert ablation.main([str(gold), "--model", "good", "--model", "bad", "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "| yalnız kurallar | 0.667 | 0.636 | 1.000 |" in text
    assert f"| {ablation.FULL} | 0.833 ± 0.236 | 0.818 ± 0.257 | 0.500 ± 0.707 |" in text
    assert "| good | 1.000 | 1.000 | 0.000 |" in text
    assert text in capsys.readouterr().out
