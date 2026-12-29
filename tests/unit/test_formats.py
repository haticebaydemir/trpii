"""Numbers the way people really type them.

The synthetic data only holds the formats that trpii/dataset/fake.py writes, so its scores say
nothing about other formats. These cases were collected apart from that generator.
"""

from __future__ import annotations

import pytest

from trpii.pipeline import build_detector

TC, TC_WRONG = "10000000146", "10000000147"
IBAN = "TR330006100519786457841326"
CARD, AMEX = "4111111111111111", "378282246310005"


detect = build_detector()


def found(text: str) -> list[tuple[str, str]]:
    return [(s.label, text[s.start : s.end]) for s in detect(text)]


@pytest.mark.parametrize(
    ("label", "text", "value"),
    [
        ("TCKN", f"TC{TC} için", TC),
        ("TCKN", f"Ayşe Kaya/{TC}", TC),
        ("TCKN", f"Ayşe Kaya,{TC},Antalya", TC),
        ("TCKN", "TC kimlik numaram 100 000 001 46", "100 000 001 46"),
        ("TCKN", "tc no 10000 000146", "10000 000146"),
        ("TCKN", f"TC kimlik numaram {TC_WRONG}", TC_WRONG),
        ("TCKN", f"TC'm {TC_WRONG}", TC_WRONG),
        ("TCKN", f"{TC_WRONG} TC kimlik numaralı hasta", TC_WRONG),
        ("VKN", "vergi numaram 123 456 7899", "123 456 7899"),
        ("VKN", "vergi kimlik no: 1234567899", "1234567899"),
        ("IBAN", "IBAN: TR 33 0006 1005 1978 6457 8413 26", "TR 33 0006 1005 1978 6457 8413 26"),
        ("IBAN", "TR33-0006-1005-1978-6457-8413-26", "TR33-0006-1005-1978-6457-8413-26"),
        ("IBAN", "TR33 0006\n1005 1978 6457 8413 26", "TR33 0006\n1005 1978 6457 8413 26"),
        ("IBAN", f"{IBAN[:-1]}7 hesabım", IBAN[:-1] + "7"),
        ("IBAN", f"{IBAN[:-1]} hesabım", IBAN[:-1]),
        ("IBAN", f"{IBAN} 1500 TL gönderdim", IBAN),
        ("IBAN", f"IBAN (TR'siz) {IBAN[2:]}", IBAN[2:]),
        ("KART", "kartım 4111.1111.1111.1111", "4111.1111.1111.1111"),
        ("KART", f"kartım {AMEX} ile", AMEX),
        ("KART", "3782 822463 10005 kartım", "3782 822463 10005"),
        ("KART", f"kart numaram {CARD[:-1]}2", CARD[:-1] + "2"),
        ("KART", f"müşteri: {CARD}", CARD),
        ("TELEFON", "tel.05321234567", "05321234567"),
        ("TELEFON", "0532 111 22 33/05321234567", "05321234567"),
        ("TELEFON", "0(532) 123 45 67", "0(532) 123 45 67"),
        ("TELEFON", "0 (532) 123 45 67", "0 (532) 123 45 67"),
        ("TELEFON", "0 532 123 45 67", "0 532 123 45 67"),
        ("TELEFON", "0532 12 34 567", "0532 12 34 567"),
        ("TELEFON", "wa.me/905321234567", "905321234567"),
        ("TELEFON", "90 532 123 45 67", "90 532 123 45 67"),
        ("TELEFON", "+90-532-123-45-67", "+90-532-123-45-67"),
        ("TELEFON", "+49 153 88483877 ararsınız", "+49 153 88483877"),
        ("TELEFON", "05321234567den arayın", "05321234567"),
        ("TELEFON", "Müşteri: 0532 123 45 67", "0532 123 45 67"),
        ("TELEFON", "Kargo 0532 123 45 67 numarasına haber versin", "0532 123 45 67"),
        ("PLAKA", "aracımın plakası 34-ABC-123", "34-ABC-123"),
        ("DOGUM_TARIHI", "doğum tarihim 13.10.82", "13.10.82"),
        ("DOGUM_TARIHI", "18 Mart 2001'de Antalya'da dünyaya geldim", "18 Mart 2001"),
        ("EPOSTA", "mailim ali.kaya @ gmail.com", "ali.kaya @ gmail.com"),
        ("EPOSTA", "ali.kaya(at)gmail.com yazın", "ali.kaya(at)gmail.com"),
    ],
)
def test_found(label: str, text: str, value: str) -> None:
    assert (label, value) in found(text)


# Copied from Word, a PDF or a web page: these look like a space or a dash.
@pytest.mark.parametrize("space", ["\u00a0", "\u2009", "\u202f", "\t", "\u200b"])
def test_unusual_spaces(space: str) -> None:
    for label, value in [
        ("TELEFON", "0532 123 45 67"),
        ("IBAN", "TR33 0006 1005 1978 6457 8413 26"),
        ("KART", "4111 1111 1111 1111"),
    ]:
        value = value.replace(" ", space)
        assert found(f"bilgi: {value} budur") == [(label, value)]


@pytest.mark.parametrize("dash", ["\u2010", "\u2011", "\u2013", "\u2212"])
def test_unusual_dashes(dash: str) -> None:
    value = "0532-123-45-67".replace("-", dash)
    assert found(f"cep {value}") == [("TELEFON", value)]


@pytest.mark.parametrize(
    "text",
    [
        "IMEI 353456789012345",
        "Ref 2345678901234",
        "sayı 5321234567890123 burada",
        "toplam 3121234567,50 TL",
        "FT-5321234567 nolu fatura",
        "2026/53212345678 esas",
        "sipariş no 05321234567",
        "müşteri no 5321234567",
        "TC vatandaşıyım, sipariş no 12345678901",
        f"abone numarası {TC_WRONG}",
        f"kayıt {TC_WRONG} bulundu",
        "05.12.2026 100 TL ve 12.05.2026 14:30",
        "+1.250.000 TL kâr",
        "ürün kodu 42-XL-1000",
        "03.04.25 tarihli fatura",
        "ISBN 978-605-1234-56-7",
        "36.884804, 30.704044",
        "ts=1735468800000",
        "tren 10 @ 14.30 kalkıyor",
    ],
)
def test_not_personal(text: str) -> None:
    assert found(text) == []
