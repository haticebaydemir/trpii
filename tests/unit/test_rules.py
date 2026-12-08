import itertools
import random

import pytest

from trpii.dataset import fake
from trpii.detect import detect


def labels(text: str) -> list[tuple[str, str]]:
    return [(s.label, text[s.start : s.end]) for s in detect(text)]


@pytest.mark.parametrize("seed", range(300))
def test_fake_values_detected_in_context(seed: int) -> None:
    rng = random.Random(seed)
    cases = {
        "TCKN": f"TC kimlik numaram {fake.tckn(rng)}, teşekkürler.",
        "IBAN": f"iade için {fake.iban(rng)} hesabımı kullanın.",
        "KART": f"kart numaram {fake.card(rng)} idi.",
        "TELEFON": f"bana {fake.phone(rng)} numarasından ulaşın.",
        "EPOSTA": f"mail: {fake.email(rng)}, bekliyorum",
        "PLAKA": f"{fake.plate(rng)} plakalı aracım",
        "VKN": f"vergi kimlik numaram {fake.vkn(rng)}.",
        "DOGUM_TARIHI": f"doğum tarihim {fake.birth_date(rng)}.",
        "PASAPORT": f"pasaport no {fake.passport(rng)}.",
    }
    for label, text in cases.items():
        got = labels(text)
        assert any(lab == label for lab, _ in got), (label, text, got)


@pytest.mark.parametrize(
    "text",
    [
        "Sipariş no 20000000282 hâlâ hazırlanıyor.",  # valid TCKN checksum, but an order number
        "abone numarası 30000000014 olan hat kapatıldı",
        "Programın 7.2.11 sürümünde hata var.",
        "v1.2.3.4 sürümüne geçtik",
        "Tutar 3.410,00 TL, randevu 09:45'te.",
        "fatura 03.04.2025 tarihinde kesildi",  # a date, but not a birth date
        "12 TL 500 kuruş",
        "Toplantı 05.03.1990'da yapıldı.",
        "Poliçe no 5105-1051-0510-5100 yenilendi",
        "Dosya No: 2025/887 karar çıktı mı?",
        "gönderi takip no 773100244 görünmüyor",
    ],
)
def test_hard_negatives(text: str) -> None:
    assert labels(text) == [], labels(text)


def test_exact_boundaries() -> None:
    t = "Tel: (0532) 123-45-67, IBAN TR33 0006 1005 1978 6457 8413 26. TC 10000000146'ya"
    assert labels(t) == [
        ("TELEFON", "(0532) 123-45-67"),
        ("IBAN", "TR33 0006 1005 1978 6457 8413 26"),
        ("TCKN", "10000000146"),
    ]


def test_no_overlaps() -> None:
    rng = random.Random(1)
    t = " ".join(f"{fake.iban(rng)} {fake.card(rng)} {fake.phone(rng)}" for _ in range(20))
    spans = detect(t)
    assert all(a.end <= b.start for a, b in itertools.pairwise(spans))
