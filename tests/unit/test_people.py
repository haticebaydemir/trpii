from __future__ import annotations

import re

import pytest
from hypothesis import given
from hypothesis import strategies as st

from trpii import Session, Span
from trpii.protect.people import relation
from trpii.protect.tokens import ANY_TOKEN_RE

NAMES = [
    "Ayşe Nur Kaya", "Ahmet Yılmaz", "AHMET YILMAZ", "ahmet yilmaz", "Ahmet Kaya",
    "Ayşe Nur", "Ahmet", "Yılmaz", "Kaya", "Nur", "Ali",
]  # fmt: skip


def names(text: str) -> list[Span]:
    pattern = "|".join(NAMES)
    return [Span(m.start(), m.end(), "KISI", 1.0, "test") for m in re.finditer(pattern, text)]


def session(**kw: object) -> Session:
    return Session(detector=names, **kw)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("name", "full", "expected"),
    [
        ("ahmet yilmaz", "Ahmet Yılmaz", ""),
        ("Ahmet", "Ahmet Yılmaz", "AD"),
        ("Ayşe Nur", "Ayşe Nur Kaya", "AD"),
        ("Nur", "Ayşe Nur Kaya", "AD"),
        ("Yılmaz", "Ahmet Yılmaz", "SOYAD"),
        ("Ayşe Kaya", "Ayşe Nur Kaya", None),
        ("Ahmet Yılmaz", "Ahmet", None),
        ("Ali", "Ahmet Yılmaz", None),
    ],
)
def test_relation(name: str, full: str, expected: str | None) -> None:
    assert relation(name, full) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Ahmet Yılmaz aradı. Ahmet Bey bekliyor.", "[KISI_1] aradı. [KISI_1_AD] Bey bekliyor."),
        ("Ahmet Bey, yani Ahmet Yılmaz", "[KISI_1_AD] Bey, yani [KISI_1]"),
        ("Ali ve Ahmet Yılmaz; Yılmaz geldi", "[KISI_1] ve [KISI_2]; [KISI_2_SOYAD] geldi"),
        ("Ahmet Yılmaz, AHMET YILMAZ, ahmet yilmaz", "[KISI_1], [KISI_1_V2], [KISI_1_V3]"),
        # two people fit: do not guess
        ("Ahmet Yılmaz, Ahmet Kaya ve Ahmet", "[KISI_1], [KISI_2] ve [KISI_3]"),
        ("Ayşe Nur Kaya, Nur ve Ayşe Nur", "[KISI_1], [KISI_1_AD] ve [KISI_1_V2]"),
    ],
)
def test_one_message(text: str, expected: str) -> None:
    s = session()
    assert s.mask(text) == expected
    assert s.restore(expected) == text


def test_full_name_learned_later() -> None:
    s = session()
    assert s.mask("Ben Ahmet") == "Ben [KISI_1]"
    assert s.mask("Ahmet Yılmaz olarak kaydedin") == "[KISI_1_TAM] olarak kaydedin"
    assert s.restore("[KISI_1], soyadınız [KISI_1_SOYAD]") == "Ahmet, soyadınız Yılmaz"


def test_llm_may_use_a_form_the_text_never_had() -> None:
    s = session()
    s.mask("Ayşe Nur Kaya")
    assert s.restore("Sayın [KISI_1_SOYAD], [kişi 1 ad] Hanım") == "Sayın Kaya, Ayşe Nur Hanım"
    assert s.restore("[KISI_1_V7] [KISI_2_AD]") == "[KISI_1_V7] [KISI_2_AD]"


def test_linking_can_be_switched_off() -> None:
    assert session(link_people=False).mask("Ahmet Yılmaz, Ahmet") == "[KISI_1], [KISI_2]"


def test_repr_counts_people_not_forms() -> None:
    s = session()
    s.mask("Ahmet Yılmaz, Ahmet, Ali")
    assert repr(s) == "Session({'KISI': 2})"


texts = st.lists(
    st.sampled_from([*NAMES, " ", ", ", "[KISI_1_AD]", "[KISI_2]", "'ın"]), max_size=12
)


@given(st.lists(texts.map(" ".join), min_size=1, max_size=4))
def test_every_message_is_restored_exactly(messages: list[str]) -> None:
    s = session()
    # A placeholder typed by the user counts as a reference, so keep them out of later messages.
    messages = messages[:1] + [re.sub(r"\[.*?\]", "", m) for m in messages[1:]]
    masked = [s.mask(m) for m in messages]
    assert [s.restore(m) for m in masked] == messages
    assert len(set(s.vault.values())) == len(s.vault)


def test_own_terms() -> None:
    s = Session(terms=["Proje Atlas", "XR-7"])
    text = "PROJE ATLAS'ta xr-7 kullandık, proje atlası bitirdik. XR-70 başka."
    masked = "[OZEL_1]'ta [OZEL_2] kullandık, [OZEL_3]ı bitirdik. XR-70 başka."
    assert s.mask(text) == masked
    assert s.restore(masked) == text


def test_instructions_have_no_example_to_copy() -> None:
    assert "_SOYAD" in Session.instructions()
    assert not ANY_TOKEN_RE.search(Session.instructions())


@pytest.mark.parametrize(
    ("answer", "restored"),
    [
        ("[KISI_1_AD] [KISI_1_SOYAD] Hanım, merhaba", "Nur Hanım, merhaba"),
        ("Sayın [KISI_1_AD] [KISI_1_SOYAD]'a", "Sayın Nur'a"),
        ("[KISI_1_AD]'ın, [KISI_1_SOYAD]'ın", "Nur'un, Nur'un"),
        ("[KISI_1_SOYAD] [KISI_1_AD]", "Nur Nur"),
        ("[KISI_1_AD], [KISI_2_AD] [KISI_2_SOYAD]", "Nur, Ahmet Yılmaz"),
        ("[KISI_1_AD] [KISI_2_SOYAD]", "Nur Yılmaz"),
        ("[KISI_1_AD] [KISI_3_SOYAD]", "Nur [KISI_3_SOYAD]"),
    ],
)
def test_parts_of_a_single_name(answer: str, restored: str) -> None:
    s = session()
    assert s.mask("Nur geldi, Ahmet Yılmaz gelmedi") == "[KISI_1] geldi, [KISI_2] gelmedi"
    assert s.restore(answer) == restored
    for size in (1, 2, 7, 13):
        stream = s.stream()
        parts = [stream.feed(answer[i : i + size]) for i in range(0, len(answer), size)]
        assert "".join([*parts, stream.flush()]) == restored
