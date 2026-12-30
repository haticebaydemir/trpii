from __future__ import annotations

import json
from pathlib import Path

import pytest

from trpii.integrations.messages import mask_messages
from trpii.protect import Session
from trpii.protect.writer import writer_of
from trpii.types import Span


@pytest.mark.parametrize(
    ("masked", "writer"),
    [
        ("Merhaba, ben [KISI_1]. Dün [KISI_2] ile görüştüm.", "[KISI_1]"),
        ("Eşim [KISI_1] gelecek. Teşekkürler, [KISI_2]", "[KISI_2]"),
        ("Eşim [KISI_1] gelecek.\nSaygılarımla\n[KISI_2]\n", "[KISI_2]"),
        ("adım [KISI_1_AD] kargom gelmedi", "[KISI_1_AD]"),
        ("Selam, [KISI_3] ben, [KISI_1] için arıyorum", "[KISI_3]"),
        ("Ben [KISI_1_AD]. Yarın gelirim. [KISI_1]", "[KISI_1_AD]"),  # one person
        # not the writer
        ("Dün [KISI_1] ile görüştüm.", None),
        ("Ben [KISI_1]'i aradım, açmadı.", None),
        ("Ben [KISI_1] ile görüştüm.", None),
        ("Ben [KISI_1] Hanım'ı bekliyorum.", None),
        ("[KISI_1] ben gelmeden çıkmış.", None),
        ("Toplantıya [KISI_1], [KISI_2]", None),
        ("Merhaba ben [KISI_1]. Gelen yazı aşağıda. [KISI_2]", None),  # two candidates
        ("", None),
    ],
)
def test_writer(masked: str, writer: str | None) -> None:
    assert writer_of(masked) == writer


@pytest.mark.parametrize("name", ["letters.jsonl", "letters_check.jsonl"])
def test_letters(name: str) -> None:
    lines = (Path(__file__).parents[2] / "data" / name).read_text("utf-8").splitlines()
    for letter in map(json.loads, lines):
        spans = [Span(s["start"], s["end"], s["label"], 1.0, "gold") for s in letter["spans"]]
        session = Session(detector=lambda text, spans=spans: spans)  # type: ignore[misc]
        writer = writer_of(session.mask(letter["text"]))
        assert (session.restore(writer) if writer else "") == letter["writer"]


def test_instructions_name_the_writer() -> None:
    assert "yazan kişi" not in Session.instructions()
    assert Session.instructions("Ben [KISI_2]").endswith("Mesajı yazan kişi [KISI_2].")


def test_only_what_the_user_wrote_counts() -> None:
    def detect(text: str) -> list[Span]:
        names = [n for n in ("Ayşe Kaya", "Can Er") if n in text]
        return [Span(text.index(n), text.index(n) + len(n), "KISI", 1.0, "test") for n in names]

    messages = [
        {"role": "user", "content": [{"type": "text", "text": "Merhaba, ben Ayşe Kaya."}]},
        {"role": "assistant", "content": "Ben Can Er, dinliyorum."},
        {"role": "user", "content": "Kargom nerede?"},
    ]
    system = mask_messages(Session(detector=detect), messages)[0]
    assert system["content"].endswith("Mesajı yazan kişi [KISI_1].")
