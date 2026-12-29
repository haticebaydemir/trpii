from __future__ import annotations

import re
import time

import pytest
from hypothesis import given
from hypothesis import strategies as st

from trpii.detect.rules.split import split_numbers
from trpii.integrations.messages import mask_messages
from trpii.protect import Session


def visible(texts: list[str]) -> str:
    """The digits that an LLM would still see."""
    masked = mask_messages(Session(), [{"role": "user", "content": t} for t in texts])
    joined = " ".join(m["content"] for m in masked if m["role"] == "user")
    return re.sub(r"\D", "", re.sub(r"\[\w+\]", "", joined))


@pytest.mark.parametrize(
    "texts",
    [
        ["Numaram 0532", "123", "45 67"],
        ["Numaram 0532", "aldım, devamı?", "123", "tamam", "45 67"],
        ["Numaram 0532", "0532'yi aldım, devamı?", "123 45 67"],
        ["telefonum 05", "32", "devamı 123 45 67"],
        ["0532", "1234567"],
        ["532", "123 45 67 bu kadar", "Peki", "0532", "123", "45 67"],
        ["TC kimlik numaram 123", "456 78", "901"],  # not a valid number
        ["100", "evet?", "000", "sonra?", "00", "peki", "146"],  # a valid one, not announced
        ["IBAN'ım TR33 0006", "1005 1978 6457", "8413 26"],
        ["kart numaram 4111", "1111", "1111", "1111"],
        ["vergi numaramız 123", "456 7890"],
        ["Telefon numaranızı alabilir miyim?", "532", "417 88 09"],
        ["Sabit telefonunuz?", "0242", "334 10 20"],
        ["T.C. kimlik numaranızı rica edeyim.", "tabii 473", "tamam", "18 29", "50 64"],
        ["TC no?", "28471936502"],  # complete, but with a typing mistake
        ["IBAN alabilir miyim?", "TR62", "0001 0012 3456", "7890 1234 56"],
        ["Beni 0545'ten arayın", "310", "2299"],
        ["0541", "pardon 0542", "333", "11 22"],
    ],
)
def test_pieces_are_masked(texts: list[str]) -> None:
    left = visible(texts)
    assert left in ("", "5321234567")  # the sixth case: "532" alone begins nothing


@pytest.mark.parametrize(
    "texts",
    [
        ["Kaç kişisiniz?", "3", "Saat kaç olsun?", "19", "Hangi gün?", "12"],
        ["sipariş numaram 0532", "123"],
        ["oda numaram 512", "3"],
        ["kartımın son dört hanesi 4111", "2"],
        ["Bedeniniz?", "38", "Boyunuz?", "175", "Kilonuz?", "62"],
        ["2024", "2025", "2026"],
        ["Toplam 1250", "3"],
        ["Telefon numaranızı alabilir miyim?", "istemiyorum", "Kaç yaşındasınız?", "34"],
        ["Kart numaranızın son dört hanesi?", "4417"],
        ["Kapı kodu?", "0512"],
        ["Saat kaçta?", "14 30", "Kaç gece?", "3"],
    ],
)
def test_other_numbers_stay(texts: list[str]) -> None:
    assert visible(texts) == re.sub(r"\D", "", " ".join(texts))


def test_message_by_message() -> None:
    session = Session()
    texts = ["Numaram 0532", "123", "45 67", "123 TL ödedim"]
    masked = [session.mask(t) for t in texts]
    assert masked == ["Numaram [TELEFON_1]", "[TELEFON_2]", "[TELEFON_3]", "123 TL ödedim"]
    assert [session.restore(m) for m in masked] == texts


def test_only_the_last_piece_when_nothing_was_announced() -> None:
    session = Session()
    assert [session.mask(t) for t in ["100 000", "001 46"]] == ["100 000", "[TCKN_1]"]


def test_parts_of_one_message() -> None:
    parts = [{"type": "text", "text": t} for t in ("Numaram 0532", "123 45 67")]
    [message] = mask_messages(Session(), [{"role": "user", "content": parts}], instructions=False)
    assert [p["text"] for p in message["content"]] == ["Numaram [TELEFON_1]", "[TELEFON_2]"]


def test_labels_and_allow_hold() -> None:
    assert Session(labels=["TCKN"]).mask("Numaram 0532") == "Numaram 0532"
    assert Session(allow=["0532"]).mask("Numaram 0532") == "Numaram 0532"


_TEXT = st.text(alphabet="0123456789 trTR.-'aumn?İ", max_size=25)


@given(st.lists(_TEXT, max_size=8))
def test_offsets_and_round_trip(texts: list[str]) -> None:
    for text, spans in zip(texts, split_numbers(texts), strict=True):
        assert all(0 <= s.start < s.end <= len(text) for s in spans)
    session = Session()
    session.look_ahead(texts)
    assert [session.restore(session.mask(t)) for t in texts] == texts


@pytest.mark.parametrize("piece", ["1 ", "0532 ", "numara ", "tr 1 ", "a-", "kart no "])
def test_long_messages_are_not_slow(piece: str) -> None:
    texts = ["Numaram 0532", piece * (50_000 // len(piece)), "123 45 67"]
    start = time.perf_counter()
    split_numbers(texts)
    assert time.perf_counter() - start < 2
