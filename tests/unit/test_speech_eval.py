from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from trpii import Span
from trpii.eval.speech import judge, locate, prepare, read_jsonl, report, score
from trpii.eval.verbalize import cardinal, verbalize


@pytest.mark.parametrize(
    ("n", "expected"),
    [
        (0, "sıfır"),
        (100, "yüz"),
        (1000, "bin"),
        (1990, "bin dokuz yüz doksan"),
        (30000, "otuz bin"),
        (2_000_001, "iki milyon bir"),
    ],
)
def test_cardinal(n: int, expected: str) -> None:
    assert cardinal(n) == expected


@pytest.mark.parametrize(
    ("label", "value", "expected"),
    [
        ("EPOSTA", "ali_kaya@gmail.com", "ali alt çizgi kaya et gmail nokta com"),
        ("PLAKA", "34 ABC 123", "otuz dört a be ce yüz yirmi üç"),
        ("DOGUM_TARIHI", "12.03.1988", "on iki mart bin dokuz yüz seksen sekiz"),
        ("DOGUM_TARIHI", "1988-03-12", "on iki mart bin dokuz yüz seksen sekiz"),
        ("KART", "4186 8483", "kırk bir seksen altı seksen dört seksen üç"),
        ("ADRES", "Gül Cad. No:5 Buca/İzmir", "Gül caddesi numara beş Buca/İzmir"),
        ("KISI", "Ayşe Kaya", "Ayşe Kaya"),
    ],
)
def test_entity_is_read_aloud(label: str, value: str, expected: str) -> None:
    text = f"Not: {value}, tamam 4.750 TL"
    span = {"start": 5, "end": 5 + len(value), "label": label}
    spoken, [new] = verbalize(text, [span], random.Random(0))
    assert spoken[new["start"] : new["end"]] == expected
    assert spoken.endswith("tamam dört bin yedi yüz elli lira")


ITEM = {
    "id": "1",
    "line": "temiz",
    "text": "merhaba ben Ayşe Kaya numaram "
    "sıfır beş yüz otuz iki yüz yirmi üç kırk beş altmış yedi",
    "spans": [
        {"start": 12, "end": 21, "label": "KISI"},
        {"start": 30, "end": 86, "label": "TELEFON"},
    ],
}


@pytest.mark.parametrize(
    ("heard", "name", "phone"),
    [
        ("Merhaba, ben Ayşe Kaya, numaram 0532 123 45 67.", "Ayşe Kaya", "0532 123 45 67"),
        ("ben Ayşe Kaya numaram sıfır beş 32 123 45 67", "Ayşe Kaya", "sıfır beş 32 123 45 67"),
        ("Merhaba ben Eyşe Gaya numaram", "Eyşe Gaya", ""),
    ],
)  # fmt: skip
def test_locate(heard: str, name: str, phone: str) -> None:
    got = [" ".join(heard[a:b] for a, b in words) for words in locate(ITEM, heard)]
    assert got == [name, phone]


def test_judge() -> None:
    words = [(0, 4), (5, 9)]
    assert judge(words, [True] * 9) == "tam"
    assert judge(words, [True] * 4 + [False] * 5) == "kısmi"
    assert judge(words, [False] * 9) == "kaçan"
    assert judge([], [False] * 9) == "yazılmamış"


def test_score_and_report() -> None:
    heard = "Merhaba ben Ayşe Kaya numaram 0532 123 45 67"
    spans = [Span(0, 7, "KISI", 1.0, "test"), Span(12, 21, "KISI", 1.0, "test")]
    res = score([ITEM], {"1": heard}, lambda text: spans)
    assert res["counts"]["KISI"]["tam"] == 1
    assert res["counts"]["TELEFON"]["kaçan"] == 1
    assert res["false_alarms"] == 1
    assert "| TELEFON | 0.00 |" in report("deneme", res)


def test_prepare_skips_unsuitable_texts(tmp_path: Path) -> None:
    texts = [
        "Bana 05321234567 numarasından ulaşabilirsiniz, teşekkürler.",
        "Bana 05321234567 numarasindan ulasabilirsiniz, tesekkurler.",
    ]
    span = {"start": 5, "end": 16, "label": "TELEFON", "attrs": {}}
    source = tmp_path / "in.jsonl"
    source.write_text(
        "\n".join(
            json.dumps({"id": str(i), "text": t, "spans": [span]}) for i, t in enumerate(texts)
        ),
        encoding="utf-8",
    )
    assert prepare(source, tmp_path / "out") == 1
    [item] = read_jsonl(tmp_path / "out" / "items.jsonl")
    assert item["text"].startswith("Bana sıfır beş yüz otuz iki")
