from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any

import pytest

from trpii.eval import external
from trpii.eval.speech import read_jsonl
from trpii.types import Span


def turn(text: str, *entities: tuple[str, str]) -> dict[str, Any]:
    annotations = [
        {"type": kind, "start": text.index(value), "end": text.index(value) + len(value)}
        | {"text": value}
        for kind, value in entities
    ]
    return {"speaker": "A", "text": text, "annotations": annotations}


GREETING = turn("Ben Dr. Ayşe Kaya'yım, doktor.", ("PERSON", "Dr. Ayşe Kaya'yım"))
PHONE = turn("Numaram 0532 123 45 67, İzmir.", ("PHONE", "0532 123 45 67"), ("CITY", "İzmir"))


def archive(folder: Path, dialogs: int = 12) -> Path:
    path = folder / "DialogPII.zip"
    chats = [{"chat_number": i, "dialog": {"turns": [GREETING, PHONE]}} for i in range(dialogs)]
    content = json.dumps({"language": "TR", "dialogs": chats}, ensure_ascii=False)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("DialogPII/dialogs/TR/TR_support.json", content)
        z.writestr("DialogPII/transcripts/TR/TR_support_transcript.json", content)
        z.writestr("DialogPII/dialogs/DE/DE_support.json", content)
        z.writestr("__MACOSX/DialogPII/dialogs/TR/TR_support.json", "x")
    return path


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("PERSON", "PERSON"),
        ("House Number", "HOUSE_NUMBER"),
        ("HOUSENUMBER", "HOUSENUMBER"),
        ("LOC-STREET", "STREET"),
        ("CODE", "CODE"),
        ("CODE_PHONE", "PHONE"),
    ],
)
def test_label_of(kind: str, expected: str) -> None:
    assert external.label_of(kind) == expected


@pytest.mark.parametrize(
    ("text", "label", "expected"),
    [
        ("Dr. Ayşe Kaya'yım", "PERSON", ["Ayşe", "Kaya"]),
        ("Ayşe Hanım", "PERSON", ["Ayşe"]),
        ("Doktor Bey", "PERSON", []),
        ("Prof. Dr. İ. Öz", "PERSON", ["İ", "Öz"]),
        ("a.kaya@ornek.com", "EMAIL", ["a.kaya@ornek.com"]),
        ("Uzman Kargo", "ORG", ["Uzman", "Kargo"]),
    ],
)
def test_words_of(text: str, label: str, expected: list[str]) -> None:
    words = external.words_of(text, {"start": 0, "end": len(text), "label": label})
    assert [text[a:b] for a, b in words] == expected


def test_prepare(tmp_path: Path) -> None:
    files, kinds, broken = external.prepare(archive(tmp_path), tmp_path / "out")
    assert set(files) == {"konusma_dev", "konusma_final", "yazi_dev", "yazi_final"}
    assert files["yazi_dev"] + files["yazi_final"] == 24
    assert kinds["PERSON"] == 24
    assert broken == 0
    dialogs = {
        name: {x["dialog"] for x in read_jsonl(tmp_path / "out" / f"{name}.jsonl")}
        for name in files
    }
    assert dialogs["yazi_dev"] == dialogs["konusma_dev"]
    assert not dialogs["yazi_dev"] & dialogs["yazi_final"]


def test_score() -> None:
    item = {"id": "a-1-0", "dialog": "a-1", "scenario": "a", "text": GREETING["text"]}
    item["spans"] = [{"start": 4, "end": 21, "label": "PERSON"}]
    start = GREETING["text"].index("Ayşe")

    def detector(_: str) -> list[Span]:
        return [
            Span(start, start + 4, "KISI", 1.0, "test"),
            Span(23, 29, "KURUM", 1.0, "test"),
        ]

    res = external.score([item], detector)
    assert res["counts"]["KISI"] == {"kısmi": 1}
    assert res["extra"] == {"KURUM": 1}
    assert "| KISI | 0.00 | 0 | 1 | 0 |" in external.report("x", res)


def test_main(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out = tmp_path / "out"
    assert external.main(["prepare", str(archive(tmp_path)), str(out)]) == 0
    assert external.main(["score", str(out), "--final"]) == 0
    assert not (out / "problems_dev.md").exists()
    assert external.main(["score", str(out)]) == 0
    assert (out / "problems_dev.md").exists()
    assert "| TELEFON | 1.00 |" in capsys.readouterr().out


def test_archive_without_turkish(tmp_path: Path) -> None:
    with zipfile.ZipFile(tmp_path / "x.zip", "w") as z:
        z.writestr("DialogPII/dialogs/DE/DE_support.json", "{}")
    assert external.main(["prepare", str(tmp_path / "x.zip"), str(tmp_path / "out")]) == 1
