"""Regression tests for rule misses found on dev_v3."""

from trpii.detect.rules.detectors import birth_date, passport, plate, vkn


def _texts(spans, text):
    return [text[s.start : s.end] for s in spans]


def test_vkn_context_after_number():
    text = "9387784086 vergi numaralı mükellefiyetimin 15 Ocak tarihli"
    assert _texts(vkn(text), text) == ["9387784086"]


def test_passport_context_after_number():
    a = "1958-07-20 doğum tarihli ve K2123579 numaralı pasaport sahibi olarak"
    b = "Ali Deniz, C98745998 numarali pasaportuyla yaptigi yurt disi seyahat"
    assert _texts(passport(a), a) == ["K2123579"]
    assert _texts(passport(b), b) == ["C98745998"]


def test_passport_needs_context():
    text = "Ürün kodu K2123579 olan ayakkabı"
    assert list(passport(text)) == []


def test_plate_lowercase_dotless_i_with_vehicle_context():
    text = "aracım 46yı2613 adına gelen otopark cezasına itiraz ediyorum"
    assert _texts(plate(text), text) == ["46yı2613"]


def test_plate_lowercase_without_context_is_ignored():
    text = "kodu 34ab123 olan ürünü iade ettim"
    assert list(plate(text)) == []


def test_birth_date_wider_lookback():
    text = "Doğum tarihimi sistemde yanlış girmişsiniz, doğrusu 28.03.1995. Düzeltir misiniz?"
    assert _texts(birth_date(text), text) == ["28.03.1995"]


def test_plain_date_is_not_birth_date():
    text = "Toplantı 28.03.2025 tarihinde saat 10:00'da yapılacak."
    assert list(birth_date(text)) == []
