from __future__ import annotations

import time

import pytest

from trpii.detect.rules.context import announced
from trpii.detect.rules.transcript import transcript
from trpii.pipeline import build_detector


@pytest.mark.parametrize(
    ("text", "label", "value"),
    [
        # an identity number that fails the checksum is still one when the text says so
        ("TC kimlik numaram da 12345678901.", "TCKN", "12345678901"),
        ("T.C. no: 123 456 789 01", "TCKN", "123 456 789 01"),
        ("SGK'lıyım, sigorta numaram 12345678901", "TCKN", "12345678901"),
        ("Vergi numaramız 1234567890", "VKN", "1234567890"),
        ("Kartım 1234 5678 1234 5678", "KART", "1234 5678 1234 5678"),
        ("TR12 3456 7890 1234 5678 9012 34 hesabına", "IBAN", "TR12 3456 7890 1234 5678 9012 34"),
        ("Pasaport numaram 487913345", "PASAPORT", "487913345"),
        ("Pasaport numarası A0834956231.", "PASAPORT", "A0834956231"),
        ("Cep numaram 0535 / 12945678.", "TELEFON", "0535 / 12945678"),
        ("Numaram +48 123 456 789 ve", "TELEFON", "+48 123 456 789"),
        ("Almanya numaram +49 176 12304 5678.", "TELEFON", "+49 176 12304 5678"),
        ("posta kodu da 06530.", "ADRES", "06530"),
        ("yani K-A-Y-A diye", "KISI", "K-A-Y-A"),
        ("L-E-İ-L-A nokta A-H-M-E-D et E-V nokta N-E-T mi", "EPOSTA", None),
        ("Y-U-S-U-F nokta D-E-M-İ-R et email nokta com", "EPOSTA", None),
    ],
)
def test_found(text: str, label: str, value: str | None) -> None:
    spans = announced(text)
    assert {(s.label, text[s.start : s.end]) for s in spans if s.label == label} == {
        (label, value or text.removesuffix(" mi"))
    }


def test_spelled_name_with_a_short_part() -> None:
    text = "Emre Can, E-M-R-E C-A-N"
    assert [text[s.start : s.end] for s in announced(text)] == ["E-M-R-E", "C-A-N"]


@pytest.mark.parametrize(
    "text",
    [
        "Kimlik bilgim kayıtlı, sipariş no 12345678901",
        "Kimliğim yanımda, takip numaram da 12345678901",
        "Toplam 12345678901 kayıt",
        "Referans kodu 12345",
        "M-R-I çektirdim, K.V.K.K. gereği",
        "h-a-y-ı-r dedim",
        "5+3 = 8 ve +10 derece",
        "Ürün kodu A-1-B-2",
        "Fiyat 1234 5678",
        "Kart limitim 50000",
    ],
)
def test_not_found(text: str) -> None:
    assert announced(text) == []


@pytest.mark.parametrize(
    ("text", "label", "value"),
    [
        ("TC kimlik numaram da 12.345.678.901.", "TCKN", "12.345.678.901"),
        (
            "Kimlik numaram 12 milyar 345 milyon 678 bin 901.",
            "TCKN",
            "12 milyar 345 milyon 678 bin 901",
        ),
        ("Numaram artı 49176123045678.", "TELEFON", "artı 49176123045678"),
        ("artı 48 milyar 123 milyon 456 bin 789", "TELEFON", None),
        ("Adresim elif.yılmaz.gmail.com", "EPOSTA", "elif.yılmaz.gmail.com"),
        ("Evet, leyla.ahmedetmedikana.net", "EPOSTA", "leyla.ahmedetmedikana.net"),
        ("şu, leah01ethastane.net", "EPOSTA", "leah01ethastane.net"),
    ],
)
def test_transcript(text: str, label: str, value: str | None) -> None:
    found = [(s.label, text[s.start : s.end]) for s in transcript(text)]
    assert set(found) == {(label, value or text)}


@pytest.mark.parametrize(
    "text", ["Ciro 12 milyar 345 milyon lira", "www.internet.com sitesi", "diyetisyen.com"]
)
def test_not_in_transcript(text: str) -> None:
    assert transcript(text) == []


def test_pipeline() -> None:
    text = "TC kimlik numaram 12345678901"
    [span] = build_detector()(text)
    assert (span.label, span.start) == ("TCKN", 18)


@pytest.mark.parametrize(
    ("text", "label", "value"),
    [
        ("Bana 537.698.893.2 numarasından ulaşın", "TELEFON", "537.698.893.2"),
        ("Tel: 0090-5328-3414-85", "TELEFON", "0090-5328-3414-85"),
        ("Bilgi için 0212  6575  479", "TELEFON", "0212  6575  479"),
        ("411.111.111.111.111.1 numaralı kartım", "KART", "411.111.111.111.111.1"),
        ("938-778-408-6 vergi numaralı", "VKN", "938-778-408-6"),
        ("doğym tarihi 11.02.1992", "DOGUM_TARIHI", "11.02.1992"),
        ("doğum tarihi 1 Oca 1990", "DOGUM_TARIHI", "1 Oca 1990"),
        ("ali.kaya [at] ornek [dot] com", "EPOSTA", "ali.kaya [at] ornek [dot] com"),
    ],
)
def test_unusual_forms(text: str, label: str, value: str) -> None:
    assert [(s.label, text[s.start : s.end]) for s in build_detector()(text)] == [(label, value)]


@pytest.mark.parametrize(
    "text",
    [
        "T.C. Bakanlığı evrak 75963327051",
        "+8.975.152 TL arttı",
        "05.12.2026 100 TL",
        "53-21-23-45-67 numaralı sipariş",
        "5333498196 numaralı sipariş nerede",
        "değişim tarihi 11.02.2026",
        "dolum tarihi 11.02.2026",
        "Sayın Gündoğdu, randevunuz 18.12.2026 günü",
    ],
)
def test_other_numbers(text: str) -> None:
    assert build_detector()(text) == []


@pytest.mark.parametrize("piece", ["a-", "a.", "abc nokta ", "12 ", "tr 1 ", "+1 ", "a.b", "0532 "])
def test_long_text_is_not_slow(piece: str) -> None:
    text = piece * (20_000 // len(piece))
    start = time.perf_counter()
    build_detector(speech=True)(text)
    assert time.perf_counter() - start < 3  # quadratic patterns needed 3 to 15 seconds
