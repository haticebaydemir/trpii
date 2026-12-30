from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from trpii.eval import answers
from trpii.eval.speech import read_jsonl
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
    assert answers.invented(x, "0532 123 45 67") == 0.0
    assert answers.invented(x, "0212 555 00 11") == 1.0
    assert answers.leftover("Sayın [KISI_4]") == answers.leftover('["KISI_4"]') == 1.0
    assert answers.right_subject(x, "Banka.") == 1.0
    assert answers.right_subject(x, "banka, sigorta") == 0.0


def test_same_value_written_otherwise() -> None:
    assert answers._stands_in("1980-08-16", "DOGUM_TARIHI", "16 Ağustos 1980'dir")
    assert answers._stands_in("4 Şubat 1980", "DOGUM_TARIHI", "04.02.1980")
    assert not answers._stands_in("1980-08-16", "DOGUM_TARIHI", "16 Temmuz 1980")
    assert answers._stands_in("Çınar Blv., No: 5", "ADRES", "Çınar Bulvarı No: 5")
    assert answers._stands_in("Çınar Blv., No: 5", "ADRES", "Çınar Blv. No: 5")
    assert not answers._stands_in("Çınar Blv., No: 5", "ADRES", "Çınar No: 5")


def test_greeting() -> None:
    text = "Eşim Pelin Erdinç gelecek. Tolga Erdinç"
    spans = [{"start": 5, "end": 17, "label": "KISI"}, {"start": 27, "end": 39, "label": "KISI"}]
    x = {"text": text, "spans": spans, "writer": "Tolga Erdinç"}

    def scores(answer: str) -> tuple[float | None, float]:
        return answers.greets_writer(x, answer), answers.greets_other(x, answer)

    assert scores("Sayın Tolga Bey, Pelin Hanım'ı bekliyoruz.") == (1.0, 0.0)
    assert scores("Sayın Erdinç,") == (1.0, 0.0)
    assert scores("Sayın Pelin Erdinç,") == (0.0, 1.0)
    assert scores("Merhaba,") == (0.0, 0.0)
    assert answers.greets_writer({**x, "writer": ""}, "Merhaba,") is None
    # spoken to, or only mentioned
    assert scores("Merhaba, Pelin Hanım, bekliyoruz.") == (0.0, 1.0)
    assert scores("Merhaba, Pelin Hanım yarın burada.") == (0.0, 0.0)
    assert scores("Pelin Hanım'a iletirim.") == (0.0, 0.0)
    assert scores("Merhaba Ali Bey, bekliyoruz.") == (0.0, 1.0)  # an invented name


@pytest.mark.parametrize("name", ["letters.jsonl", "letters_check.jsonl"])
def test_letters(name: str) -> None:
    letters = read_jsonl(Path(__file__).parents[2] / "data" / name)
    assert len(letters) == 40
    for x in letters:
        names = [x["text"][s["start"] : s["end"]] for s in x["spans"]]
        if x["writer"]:
            assert x["writer"] in names and len(names) > 1
        assert answers.greets_writer(x, x["writer"]) == (1.0 if x["writer"] else None)
        assert answers.greets_other(x, next(n for n in names if n != x["writer"])) == 1.0
        assert answers.tasks_of(x) == ["cevap"]


def test_run_report_and_resume(tmp_path: Path) -> None:
    seen: list[list[dict[str, str]]] = []

    def llm(messages: list[dict[str, str]]) -> str:
        seen.append(messages)
        text = messages[-1]["content"].split("Metin:\n")[1]
        return "banka" if "konusu hangisi" in messages[-1]["content"] else text

    items = [item(i) for i in range(4)] + [{**item(4), "writer": "Ayşe Kaya"}]
    path = tmp_path / "answers.jsonl"
    records = answers.run(items, build_detector(), llm, path, "x")
    assert len(seen) == len(records) == (4 * 3 + 1) * 2
    hidden = [m for m in seen if m[0]["role"] == "system"]
    assert len(hidden) == 13 and all("0532" not in m[-1]["content"] for m in hidden)
    assert all(r["answer"] in (r["text"], "banka") for r in records)

    table = answers.report(items, records)
    assert "| yeniden yazma: korunan değer ↑ | 4 | 1.000 | 1.000 | +0.000" in table

    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join(lines[:10]) + "\n", encoding="utf-8")  # stopped early
    seen.clear()
    assert answers.run(items, build_detector(), llm, path, "x") == records
    assert len(seen) == 16
    assert len({json.dumps(r) for r in map(json.loads, path.read_text("utf-8").splitlines())}) == 26


def test_larger_limit_adds_texts() -> None:
    items = [item(i) for i in range(9)]
    assert answers.choose(items, 3) == answers.choose(items, 6)[:3]


def test_only_this_computer() -> None:
    with pytest.raises(ValueError, match="this computer"):
        answers.ask_ollama("https://example.com", "x")
