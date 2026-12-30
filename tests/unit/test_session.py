from __future__ import annotations

import re

import pytest
from hypothesis import given
from hypothesis import strategies as st

from trpii import Session, Span

WORDS = {
    "Ahmet Yılmaz": "KISI",
    "Ayşe": "KISI",
    "Umut": "KISI",
    "Koç Holding": "KURUM",
    "05321234567": "TELEFON",
    "4 Şubat 2004": "DOGUM_TARIHI",
}


def fake_detect(text: str) -> list[Span]:
    pattern = "|".join(map(re.escape, WORDS))
    return [
        Span(m.start(), m.end(), WORDS[m.group()], 1.0, "test") for m in re.finditer(pattern, text)
    ]


def session(**kw: object) -> Session:
    return Session(detector=fake_detect, **kw)  # type: ignore[arg-type]


pieces = st.lists(
    st.one_of(
        st.sampled_from(
            [
                *WORDS,
                "[KISI_1]",
                "[kişi 2]",
                "[KISI_1_AD]",
                "[KISI_",
                "1]",
                "[",
                "]",
                "'ın ",
                " ",
                "😀",
            ]
        ),
        st.text(max_size=6),
    ),
    max_size=14,
).map("".join)


def test_mask_and_restore() -> None:
    s = session()
    text = "Ben Ahmet Yılmaz, numaram 05321234567. Ahmet Yılmaz'ın doğumu 4 Şubat 2004."
    masked = s.mask(text)
    assert masked == "Ben [KISI_1], numaram [TELEFON_1]. [KISI_1]'ın doğumu [DOGUM_TARIHI_1]."
    assert s.restore(masked) == text


def test_same_value_keeps_its_token_across_messages() -> None:
    s = session()
    assert s.mask("Ayşe geldi") == "[KISI_1] geldi"
    assert s.mask("Ahmet Yılmaz ve Ayşe") == "[KISI_2] ve [KISI_1]"


@given(pieces)
def test_round_trip(text: str) -> None:
    s = session()
    assert s.restore(s.mask(text)) == text


@given(pieces)
def test_no_detected_value_survives(text: str) -> None:
    assert not fake_detect(session().mask(text))


@given(pieces, st.lists(st.integers(1, 7), min_size=1, max_size=20))
def test_stream_equals_restore(text: str, sizes: list[int]) -> None:
    s = session()
    s.mask("Ayşe, Umut ve 4 Şubat 2004")
    answer = text + "[KISI_1] [ DOGUM_TARIHI_1 soyad ] [KISI_2" + text
    stream, out, pos, i = s.stream(), "", 0, 0
    while pos < len(answer):
        n = sizes[i % len(sizes)]
        out += stream.feed(answer[pos : pos + n])
        pos, i = pos + n, i + 1
    assert out + stream.flush() == s.restore(answer)


@pytest.mark.parametrize("token", ["[KISI_1]", "[kisi_1]", "[KİŞİ_1]", "[Kişi 1]", "[ KISI-1 ]"])
def test_restore_accepts_small_changes(token: str) -> None:
    s = session()
    s.mask("Ayşe")
    assert s.restore(f"Merhaba {token}!") == "Merhaba Ayşe!"


@pytest.mark.parametrize(
    ("answer", "restored"),
    [
        ('{"kisiler": ["KISI_1"]}', '{"kisiler": ["Selin Demir"]}'),
        ("Sayın KISI_1,", "Sayın Selin Demir,"),
        ("[KISI\\_1] ve KISI\\_1", "Selin Demir ve Selin Demir"),
        ("KISI_1'e", "Selin Demir'e"),
        ("KISI_1'KISI_1", "Selin Demir'Selin Demir"),
        ("kisi_1 KISI 1 KISI_12 KISI_1_x X_KISI_1 KISI_1A",) * 2,  # only the exact form
    ],
)
def test_lost_brackets(answer: str, restored: str) -> None:
    s = Session(detector=lambda t: [Span(0, 11, "KISI", 1.0, "test")] if "aradı" in t else [])
    assert s.mask("Selin Demir aradı") == "[KISI_1] aradı"
    assert s.restore(answer) == restored
    for size in (1, 2, 5):
        stream = s.stream()
        parts = [stream.feed(answer[i : i + size]) for i in range(0, len(answer), size)]
        assert "".join([*parts, stream.flush()]) == restored


def test_unknown_token_is_left_alone() -> None:
    assert session().restore("[KISI_9] ve [1] ve [KISI_]") == "[KISI_9] ve [1] ve [KISI_]"


def test_placeholder_in_user_text_is_not_reused() -> None:
    s = session()
    assert s.mask("[KISI_1] yazısı ve Ayşe") == "[KISI_1] yazısı ve [KISI_2]"


def test_labels_and_allow() -> None:
    text = "Ayşe, Koç Holding, 05321234567"
    assert session(labels=["TELEFON"]).mask(text) == "Ayşe, Koç Holding, [TELEFON_1]"
    assert session(allow=["Koç Holding"]).mask(text) == "[KISI_1], Koç Holding, [TELEFON_1]"


def test_missed_repeat_is_masked_but_common_word_is_not() -> None:
    def first_only(text: str) -> list[Span]:
        return [s for s in fake_detect(text) if s.start < 20]

    s = Session(detector=first_only)
    masked = s.mask("Umut, Ahmet Yılmaz. Uzun bir cümle; Ahmet Yılmaz geldi. Umut var.")
    assert masked == "[KISI_1], [KISI_2]. Uzun bir cümle; [KISI_2] geldi. Umut var."


def test_audit() -> None:
    s = session()
    s.mask("Ayşe")
    assert s.audit("Merhaba [KISI_1]").clean
    report = s.audit("Ayşe, sizi Koç Holding aradı")
    assert [x.label for x in report.leaked] == ["KISI"]
    assert [x.label for x in report.new] == ["KURUM"]


def test_repr_hides_values() -> None:
    s = session()
    s.mask("Ayşe 05321234567")
    assert repr(s) == "Session({'KISI': 1, 'TELEFON': 1})"


def test_default_detector_finds_structured_types() -> None:
    s = Session()
    assert s.mask("mail: ali.kaya@gmail.com") == "mail: [EPOSTA_1]"


def test_bad_arguments() -> None:
    with pytest.raises(ValueError):
        Session("models/x", detector=fake_detect)
    with pytest.raises(ValueError):
        Session(detector=lambda t: [Span(0, 1, "X9", 1.0, "test")]).mask("abc")
