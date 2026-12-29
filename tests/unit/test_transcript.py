from __future__ import annotations

import pytest

from trpii import Session, Span
from trpii.detect.rules.transcript import transcript, whole_company_names


def found(text: str) -> list[tuple[str, str]]:
    return [(s.label, text[s.start : s.end]) for s in transcript(text)]


@pytest.mark.parametrize(
    ("text", "label", "value"),
    [
        ("Nehir Çetin TC 215.78 156.50.0", "TCKN", "215.78 156.50.0"),
        ("Müvekkilim Karatece 741-950-3843-82 adına", "TCKN", "741-950-3843-82"),
        ("Bana 776337-39072 kimlik numarası ile", "TCKN", "776337-39072"),
        ("938-77-840-86 vergin maralı mükellef", "VKN", "938-77-840-86"),
        ("fatura Mavi Grup ve kene 189-16-348-93 adına", "VKN", "189-16-348-93"),
        ("telefonum 533-650-690-751 bir an önce", "TELEFON", "533-650-690-751"),
        ("Hamza Bey'e 0550-980-242-45 numaralı hattan", "TELEFON", "0550-980-242-45"),
        ("Bilgi için Demirci 0211 2657 54 79", "TELEFON", "0211 2657 54 79"),
        (
            "sipariş verdim, 53 16 64 46 59 51 40 72 numaralı kartımdan",
            "KART",
            "53 16 64 46 59 51 40 72",
        ),
        (
            "Aylığım TR79-006-4010-390-330-287-1158-7148 hesaba",
            "IBAN",
            "TR79-006-4010-390-330-287-1158-7148",
        ),
        (
            "bedelin TV 44 00 01 00 89 57 74 03 80 277 85 14 no",
            "IBAN",
            "TV 44 00 01 00 89 57 74 03 80 277 85 14",
        ),
        ("02 M1018 plakalı aracım", "PLAKA", "02 M1018"),
        ("Aracım 39 Nefe 1100 adına", "PLAKA", "39 Nefe 1100"),
        ("aracımın plakası 66'a 3733 olmalı", "PLAKA", "66'a 3733"),
        ("Pasaport numaram M3178 1490 olarak", "PASAPORT", "M3178 1490"),
        ("dekontu furkan.unal.com adresinden attım", "EPOSTA", "furkan.unal.com"),
        (
            "siparişi burak alt çizgi sonmez 1979 at yandex.com ile",
            "EPOSTA",
            "burak alt çizgi sonmez 1979 at yandex.com",
        ),
    ],
)
def test_found(text: str, label: str, value: str) -> None:
    assert found(text) == [(label, value)]


@pytest.mark.parametrize(
    "text",
    [
        "Abone numaram 542 870 2639 51 tutarı çeksinler",
        "Takip numara 780-4510-20036 hâlâ dağıtımda",
        "7.845.293.366 takip numaralı koli hasarlı",
        "5031-88-42-71 6 numaralı abonelik bana ait değil",
        "Toplam 1.250.000.000 lira ödendi",
        "Hayat.net faturam 487,90 lira gelmiş",
        "Uygulamanın 4.12.3 sürümü açılmıyor",
        "12 Kasım 2026 günü saat 14.30'da geldim",
        "belge 2026-004417 numarasıyla kayıtlı",
        "1, 2, 3, 4, 5, 6, 7, 8, 9, 10 diye saydı",
        "plakamı 12 Kasım 2026 günü değiştirdim",
        "Yıldız Mahallesi 4894 Sokak numara 142 kat 2 daire 18",
    ],
)
def test_not_personal(text: str) -> None:
    assert found(text) == []


def test_speech_mode_is_off_by_default() -> None:
    text = "telefonum 533-650-690-751"
    assert Session().mask(text) == text
    s = Session(speech=True)
    assert s.mask(text) == "telefonum [TELEFON_1]"
    assert s.restore("[TELEFON_1]") == "533-650-690-751"


def test_speech_needs_the_built_in_detector() -> None:
    with pytest.raises(ValueError):
        Session(detector=lambda text: [], speech=True)


def test_whole_company_name() -> None:
    text = "Alıcı Kuzey Tekstil Limited şirketi, Ayşe"
    spans = [Span(6, 27, "KURUM", 0.9, "model"), Span(37, 41, "KISI", 0.9, "model")]
    got = whole_company_names(text, spans)
    assert [text[s.start : s.end] for s in got] == ["Kuzey Tekstil Limited şirketi", "Ayşe"]
