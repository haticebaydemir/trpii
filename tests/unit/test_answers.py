from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from trpii.eval import answers
from trpii.pipeline import build_detector


def item(i: int = 0) -> dict[str, Any]:
    text = f"Ben Ayşe Kaya, Lale Mah. No {i}, telefonum 0532 123 45 67."
    spans = [
        {"start": text.index(v), "end": text.index(v) + len(v), "label": label}
        for v, label in (
            ("Ayşe Kaya", "KISI"),
            (f"Lale Mah. No {i}", "ADRES"),
            ("0532 123 45 67", "TELEFON"),
        )
    ]
    return {"id": str(i), "text": text, "spans": spans, "meta": {"domain": "banka"}}


def test_checks() -> None:
    x = item()
    good = "Sayın Ayşe Kaya'nın Lale Mahallesi No: 0 adresi ve (0532) 1234567 numarası"
    assert answers.kept(x, good) == 1.0
    assert answers.kept(x, "Ayşe Kaya") == pytest.approx(1 / 3)
    assert answers.named(x, "Merhaba Ayşe Hanım") == 1.0
    assert answers.named(x, "Merhaba") == 0.0
    assert answers.named({**x, "spans": x["spans"][1:]}, "Merhaba") is None
    assert answers.invented(x, "0532 123 45 67") == 0.0
    assert answers.invented(x, "0212 555 00 11") == 1.0
    assert answers.leftover("Sayın [KISI_4]") == 1.0
    assert answers.right_subject(x, "Banka.") == 1.0
    assert answers.right_subject(x, "banka, sigorta") == 0.0


def test_run_report_and_resume(tmp_path: Path) -> None:
    seen: list[list[dict[str, str]]] = []

    def llm(messages: list[dict[str, str]]) -> str:
        seen.append(messages)
        text = messages[-1]["content"].split("Metin:\n")[1]
        return "banka" if "konusu hangisi" in messages[-1]["content"] else text

    items = [item(i) for i in range(5)]
    path = tmp_path / "answers.jsonl"
    records = answers.run(items, build_detector(), llm, path, "x")
    assert len(seen) == len(records) == 5 * 4 * 2
    hidden = [m for m in seen if m[0]["role"] == "system"]
    assert len(hidden) == 20 and all("0532" not in m[-1]["content"] for m in hidden)
    assert all(r["answer"] in (r["text"], "banka") for r in records)

    table = answers.report(items, records)
    assert "| yeniden yazma: korunan değer ↑ | 5 | 1.000 | 1.000 | +0.000" in table

    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(lines[:10]) + "\n", encoding="utf-8")  # stopped early
    seen.clear()
    assert answers.run(items, build_detector(), llm, path, "x") == records
    assert len(seen) == 30
    assert len({json.dumps(r) for r in map(json.loads, path.read_text("utf-8").splitlines())}) == 40


def test_larger_limit_adds_texts() -> None:
    items = [item(i) for i in range(9)]
    assert answers.choose(items, 3) == answers.choose(items, 6)[:3]


def test_only_this_computer() -> None:
    with pytest.raises(ValueError, match="this computer"):
        answers.ask_ollama("https://example.com", "x")
