from __future__ import annotations

import json
from pathlib import Path

import pytest

from trpii import Session
from trpii.detect.lexicon import known_orgs
from trpii.predict import main


def found(text: str) -> list[str]:
    return [text[s.start : s.end] for s in known_orgs(text)]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Akbank hesabım için arıyorum.", ["Akbank"]),
        ("Halkbank'tan aradılar, TEB'e geçtim.", ["Halkbank", "TEB"]),
        ("akbanktan para çektim", ["akbank"]),
        ("İŞ BANKASI ve is bankasi", ["İŞ BANKASI", "is bankasi"]),
        ("kuveyt türk, KUVEYTTÜRK", ["kuveyt türk", "KUVEYTTÜRK"]),
        ("QNB Finansbank şubesi", ["QNB Finansbank"]),
        ("Garanti BBVA kartım", ["Garanti BBVA"]),
        ("e-Devlet'ten, edevletten ve E-DEVLET'E", ["e-Devlet", "edevlet", "E-DEVLET"]),
        ("PTT Kargo ile geldi 😀 sgk'ya sordum", ["PTT Kargo", "sgk"]),
    ],
)
def test_found(text: str, expected: list[str]) -> None:
    assert sorted(found(text)) == sorted(expected)


@pytest.mark.parametrize(
    "text",
    [
        "Garanti süresi doldu.",
        "Ziraat mühendisiyim.",
        "ing. sınavına girdim",
        "Ahmet'e devlet baktı.",
        "Vodafone Park'ta maç var.",
        "yapı kredisi çektim",
        "bankaya gittim, kargo gelmedi",
        "TEBRİKLER",
    ],
)
def test_not_found(text: str) -> None:
    assert found(text) == []


def test_session_masks_known_organisation() -> None:
    s = Session()
    assert s.mask("Akbank'tan aradılar") == "[KURUM_1]'tan aradılar"
    assert Session(allow=["Akbank"]).mask("Akbank'tan aradılar") == "Akbank'tan aradılar"


def test_predict_can_switch_it_off(tmp_path: Path) -> None:
    src, dst = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    src.write_text(json.dumps({"id": "1", "text": "Akbank"}) + "\n", encoding="utf-8")
    assert main([str(src), str(dst)]) == 0
    assert len(json.loads(dst.read_text(encoding="utf-8"))["spans"]) == 1
    assert main([str(src), str(dst), "--no-lexicon"]) == 0
    assert json.loads(dst.read_text(encoding="utf-8"))["spans"] == []
