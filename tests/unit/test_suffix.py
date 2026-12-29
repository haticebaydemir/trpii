from __future__ import annotations

from collections import Counter

import pytest
from hypothesis import given
from hypothesis import strategies as st

from trpii import Session, Span
from trpii.protect import suffix
from trpii.protect.suffix import fit


@pytest.mark.parametrize(
    ("value", "label", "forms"),
    [
        # value, then dative, accusative, genitive, locative, ablative, instrumental
        ("Ayşe", "KISI", "ye yi nin de den yle"),
        ("Ahmet", "KISI", "e i in te ten le"),
        ("Ahmet Yılmaz", "KISI", "a ı ın da dan la"),
        ("Umut", "KISI", "a u un ta tan la"),
        ("Gülşah", "KISI", "a ı ın ta tan la"),
        ("Ömür", "KISI", "e ü ün de den le"),
        ("Tuğba", "KISI", "ya yı nın da dan yla"),
        ("Barış", "KISI", "a ı ın ta tan la"),
        ("Kemal", "KISI", "e i in de den le"),
        ("Resul", "KISI", "e ü ün de den le"),
        ("Akbank", "KURUM", "a ı ın ta tan la"),
        ("SGK", "KURUM", "ya yı nın da dan yla"),
        ("PTT", "KURUM", "ye yi nin de den yle"),
        ("AKM", "KURUM", "ye yi nin de den yle"),
        ("TEB", "KURUM", "e i in de den le"),
        ("ODTÜ", "KURUM", "ye yü nün de den yle"),
        ("Koç Holding A.Ş.", "KURUM", "ye yi nin de den yle"),
        ("Sağlık Bakanlığı", "KURUM", "na nı nın nda ndan yla"),
        ("Ege Üniversitesi", "KURUM", "ne ni nin nde nden yle"),
        ("Türk Hava Yolları", "KURUM", "na nı nın nda ndan yla"),
        ("Yemeksepeti", "KURUM", "ne ni nin nde nden yle"),
        ("Pepsi", "KURUM", "ye yi nin de den yle"),
        ("Mavi Seyahat", "KURUM", "e i in te ten le"),
        ("Türkiye Petrol", "KURUM", "e ü ün de den le"),
        ("Merkez Oteli", "KURUM", "ne ni nin nde nden yle"),
        ("Fener Kreşi", "KURUM", "ne ni nin nde nden yle"),
        ("Umut Fonu", "KURUM", "na nu nun nda ndan yla"),
        ("Atatürk Caddesi", "ADRES", "ne ni nin nde nden yle"),
        ("0532 123 45 67", "TELEFON", "ye yi nin de den yle"),
        ("0532 123 45 40", "TELEFON", "a ı ın ta tan la"),
        ("0532 123 45 00", "TELEFON", "a ı ın da dan la"),
        ("07 ABC 123", "PLAKA", "e ü ün te ten le"),
        ("12.03.1990", "DOGUM_TARIHI", "a ı ın da dan la"),
        ("12.03.2000", "DOGUM_TARIHI", "e i in de den le"),
        ("ali@ornek.com", "EPOSTA", "a u un da dan la"),
        ("ali@ornek.com.tr", "EPOSTA", "ye yi nin de den yle"),
    ],
)
def test_cases(value: str, label: str, forms: str) -> None:
    for written in ("a ı ın da dan la", "ye yi nin de den yle", "na nü nün nda nden yla"):
        got = [fit(s, value, label) for s in written.split()]
        assert " ".join(got) == forms


@pytest.mark.parametrize(
    ("written", "value", "expected"),
    [
        ("lara", "Ayşe", "lere"),
        ("daki", "Ahmet", "teki"),
        ("nınki", "Ahmet", "inki"),
        ("dır", "Ahmet", "tir"),
        ("ydı", "Ahmet", "ti"),
        ("mış", "Ayşe", "ymiş"),
        ("dakiler", "Ahmet", "tekiler"),
        ("A", "Ayşe", "YE"),
        ("IN", "Ahmet", "İN"),
        ("s", "Ahmet", "s"),  # English
        ("cığım", "Ayşe", "cığım"),  # not known: left alone
    ],
)
def test_other_suffixes(written: str, value: str, expected: str) -> None:
    assert fit(written, value, "KISI") == expected


def test_every_form_belongs_to_one_template() -> None:
    endings = [suffix.Ending(v, x) for v in "aeıioöuü" for x in (v, "n", "t")]
    endings += [suffix.Ending(v, v, True) for v in "ıiuü"]
    forms = {(suffix._write(t, e), t) for t in suffix.TEMPLATES for e in endings}
    assert not [f for f, n in Counter(f for f, _ in forms).items() if n > 1]


def test_value_without_sound() -> None:
    assert fit("a", "...", "OZEL") == "a"


def session(value: str, label: str = "KISI", **options: bool) -> Session:
    def detector(text: str) -> list[Span]:
        start = text.find(value)
        return [Span(start, start + len(value), label, 1.0, "test")] if start >= 0 else []

    return Session(detector=detector, **options)


def test_restore() -> None:
    s = session("Ayşe")
    s.mask("Ayşe aradı")
    assert s.restore("[KISI_1]'a yaz, [KISI_1]’dan sor.") == "Ayşe'ye yaz, Ayşe’den sor."
    assert s.restore("[KISI_9]'a yaz") == "[KISI_9]'a yaz"
    assert s.restore("[KISI_1] 'a' harfi") == "Ayşe 'a' harfi"


def test_text_of_the_user_is_not_corrected() -> None:
    s = session("Ayşe")
    text = "Ayşe'a yazdım"  # the user's own mistake comes back as it was
    assert s.restore(s.mask(text)) == text


def test_can_be_switched_off() -> None:
    s = session("Ayşe", fit_suffixes=False)
    s.mask("Ayşe aradı")
    assert s.restore("[KISI_1]'a yaz") == "Ayşe'a yaz"


@given(st.lists(st.integers(1, 5), min_size=1, max_size=30))
def test_stream(sizes: list[int]) -> None:
    s = session("Ayşe")
    s.mask("Ayşe aradı")
    answer = "[KISI_1]'a, [KISI_1]'nın, [KISI_1]’dan ve [KISI_1]; it's [KISI_1]'"
    stream, out, pos = s.stream(), "", 0
    for n in sizes:
        out += stream.feed(answer[pos : pos + n])
        pos += n
    out += stream.feed(answer[pos:])
    assert out + stream.flush() == s.restore(answer)
    assert s.restore(answer) == "Ayşe'ye, Ayşe'nin, Ayşe’den ve Ayşe; it's Ayşe'"
