from __future__ import annotations

import time
from typing import Any

import pytest

from trpii import Session, Span


@pytest.mark.parametrize("labels", [["PHONE"], ["telefon"], ["TELEFON", "KİŞİ"]])
def test_a_mistyped_label_is_an_error(labels: list[str]) -> None:
    # It used to be ignored, and everything was sent out unmasked.
    with pytest.raises(ValueError, match="unknown labels"):
        Session(labels=labels)


@pytest.mark.parametrize("name", ["labels", "allow", "terms"])
def test_one_text_instead_of_a_list_is_an_error(name: str) -> None:
    given: dict[str, Any] = {name: "TELEFON"}
    with pytest.raises(TypeError, match=name):
        Session(**given)


def test_labels_still_work() -> None:
    text = "Numaram 0532 123 45 67, ali@ornek.com"
    assert Session(labels=iter(["TELEFON"])).mask(text) == "Numaram [TELEFON_1], ali@ornek.com"
    own = Session(detector=lambda t: [Span(0, 3, "RENK", 1.0, "x")], labels=["RENK"])
    assert own.mask("mor kalem") == "[RENK_1] kalem"


@pytest.mark.parametrize(
    "piece", ["beş yüz otuz iki ", "07 ABC 123 ", "https://x.y/0532 123 45 67 ", "0532 123 45 67 "]
)
def test_long_texts_take_time_in_proportion(piece: str) -> None:
    # 100,000 letters of the first one once used up all memory.
    text = (piece * 10_000)[:100_000]
    session = Session()
    start = time.perf_counter()
    session.restore(session.mask(text))
    assert time.perf_counter() - start < 20
