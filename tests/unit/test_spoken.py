from __future__ import annotations

import random

import pytest
from hypothesis import given
from hypothesis import strategies as st

from trpii import Session, Span
from trpii.detect.lexicon import drop_suffixed, known_orgs
from trpii.detect.rules.spoken import spoken

UNITS = ["sıfır", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]


def say(number: str) -> str:
    """Read up to three digits as one number; leading zeros one by one."""
    out = []
    while number[:1] == "0":
        out.append("sıfır")
        number = number[1:]
    if len(number) == 3:
        out += [*([UNITS[int(number[0])]] if number[0] != "1" else []), "yüz"]
        number = number[1:].lstrip("0")
    if len(number) == 2:
        out.append(TENS[int(number[0])])
        number = number[1:].lstrip("0")
    if number:
        out.append(UNITS[int(number)])
    return " ".join(out)


def speak(digits: str, rng: random.Random) -> str:
    """Read a number aloud in random groups of one to three digits."""
    out = []
    while digits:
        n = rng.choice([1, 2, 2, 3, 3])
        out.append(say(digits[:n]))
        digits = digits[n:]
    return rng.choice([" ", ", "]).join(out)


def found(text: str) -> list[tuple[str, str]]:
    return [(s.label, text[s.start : s.end]) for s in spoken(text)]


@pytest.mark.parametrize("seed", range(200))
def test_any_way_of_reading(seed: int) -> None:
    rng = random.Random(seed)

    def digits(n: int) -> str:
        return "".join(rng.choice("0123456789") for _ in range(n))

    phone = "05" + digits(9)
    cases = [
        ("TELEFON", "Bana {} numarasından ulaşın.", speak(phone, rng)),
        ("TELEFON", "Yeni hattım artı doksan {}, not alın", speak(phone[1:], rng)),
        ("TCKN", "TC kimlik numaram {}.", speak("1" + digits(10), rng)),
        ("IBAN", "İade için te re {} hesabını kullanın.", speak("9" + digits(23), rng)),
        ("KART", "Kart numaram {} idi.", speak("4" + digits(15), rng)),
        ("VKN", "Vergi numaramız {}.", speak("7" + digits(9), rng)),
    ]
    for label, frame, value in cases:
        text = frame.format(value)
        got = found(text)
        assert [g[0] for g in got] == [label], text
        assert value in got[0][1]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "numaram sıfır beş yüz otuz iki yüz yirmi üç kırk beş altmış yedi",
            ("TELEFON", "sıfır beş yüz otuz iki yüz yirmi üç kırk beş altmış yedi"),
        ),
        ("0532 yüz yirmi üç 45 67'den arayın", ("TELEFON", "0532 yüz yirmi üç 45 67")),
        (
            "SIFIR BEŞYÜZ OTUZİKİ ııı yüz yirmi üç, kırkbeş altmış yediden ara",
            ("TELEFON", "SIFIR BEŞYÜZ OTUZİKİ ııı yüz yirmi üç, kırkbeş altmış yedi"),
        ),
        (
            "çift sıfır doksan beş yüz otuz iki yüz yirmi üç kırk beş altmış yedi",
            ("TELEFON", "çift sıfır doksan beş yüz otuz iki yüz yirmi üç kırk beş altmış yedi"),
        ),
        (
            "doğum tarihim on iki mart bin dokuz yüz seksen sekiz",
            ("DOGUM_TARIHI", "on iki mart bin dokuz yüz seksen sekiz"),
        ),
        ("5 Mayıs iki bin dörtte doğdum", ("DOGUM_TARIHI", "5 Mayıs iki bin dört")),
        (
            "doğum tarihi on iki sıfır üç bin dokuz yüz doksan",
            ("DOGUM_TARIHI", "on iki sıfır üç bin dokuz yüz doksan"),
        ),
        (
            "mailim ayşe nokta kaya et gmail nokta com olacak",
            ("EPOSTA", "ayşe nokta kaya et gmail nokta com"),
        ),
    ],
)
def test_examples(text: str, expected: tuple[str, str]) -> None:
    assert found(text) == [expected]


@pytest.mark.parametrize(
    "text",
    [
        "iki yüz elli bin lira ödedim",
        "sipariş numaram sıfır beş yüz otuz iki yüz yirmi üç kırk beş altmış yedi",
        "on iki mart iki bin yirmi altıda toplantı var",
        "saat on beş otuzda, yüz yirmi üç numaralı oda",
        "0532 123 45 67",  # ordinary rules handle plain digits
        "bir iki üç dört beş altı yedi sekiz dokuz on",
        "Yüzüne baktım, binlerce kişi vardı, onu sordum",
        "et aldım, nokta koydum",
    ],
)
def test_not_personal(text: str) -> None:
    assert found(text) == []


words = st.sampled_from([*UNITS, *TENS[1:], "yüz", "bin", "çift", "artı", "te re", "0", "12", "TC"])


@given(st.lists(st.one_of(words, st.text(max_size=4)), max_size=30).map(" ".join))
def test_offsets_are_always_valid(text: str) -> None:
    for s in spoken(text):
        assert 0 <= s.start < s.end <= len(text)
    s2 = Session()
    assert s2.restore(s2.mask(text)) == text


def test_session_masks_spoken_phone() -> None:
    text = "numaram sıfır beş yüz otuz iki yüz yirmi üç kırk beş altmış yedi"
    s = Session()
    assert s.mask(text) == "numaram [TELEFON_1]"
    assert s.restore("[TELEFON_1]") == text.removeprefix("numaram ")


def test_suffix_is_not_part_of_a_known_name() -> None:
    text = "dün halkbanktan ve halkbank kadıköy şubesinden"
    known = known_orgs(text)
    model = [Span(4, 15, "KURUM", 0.9, "model"), Span(19, 35, "KURUM", 0.9, "model")]
    assert drop_suffixed(text, model, known) == model[1:]


def test_many_digits_do_not_hang() -> None:
    assert spoken("1" * 60 + "a") == []
    assert spoken("bir" * 40 + "a" + "1 " * 60 + "a") == []
