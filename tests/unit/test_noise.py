from __future__ import annotations

import random
from typing import Any

import pytest

from trpii.dataset import fake, noise, pools
from trpii.dataset.generate import fill
from trpii.model.infer import _is_particle

TEXT = "Merhaba, ben Işıl Kaya'dan aradım. Numaram 0532 123 45 67, teşekkürler değil mi?"


def record() -> dict[str, Any]:
    start, phone = TEXT.index("Işıl"), TEXT.index("0532")
    return {
        "id": "1",
        "text": TEXT,
        "spans": [
            {"start": start, "end": start + 9, "label": "KISI", "attrs": {}},
            {"start": phone, "end": phone + 14, "label": "TELEFON", "attrs": {}},
        ],
    }


def values(rec: dict[str, Any]) -> list[str]:
    return [rec["text"][s["start"] : s["end"]] for s in rec["spans"]]


@pytest.mark.parametrize("change", sorted({c.__name__ for c in noise.CHANGES}))
@pytest.mark.parametrize("seed", range(20))
def test_spans_follow_the_text(change: str, seed: int) -> None:
    out = getattr(noise, change)(record(), random.Random(seed))
    name, phone = values(out)
    assert phone == "0532 123 45 67"
    assert name[0] in "Iıi" and name.strip() == name
    assert abs(len(name) - 9) <= 4


def test_changes() -> None:
    rng = random.Random(0)
    assert values(noise.small_letters(record(), rng))[0] == "ışıl kaya"
    assert values(noise.capital_names(record(), rng))[0] == "IŞIL KAYA"
    assert "Işıl Kayadan" in noise.no_apostrophe(record(), rng)["text"]


def test_add_noise_always_changes_something_in_long_texts() -> None:
    changed = [noise.add_noise(record(), random.Random(i))["text"] != TEXT for i in range(50)]
    assert sum(changed) > 40


def test_training_addresses_are_not_in_the_test_pools() -> None:
    old = {x.lower() for x in fake.MAHALLE_KOK + fake.SOKAK_KOK}
    assert not old & {x.lower() for x in pools.NEIGHBOURHOODS + pools.STREETS}
    rng = random.Random(0)
    for _ in range(300):
        address = fake.address(rng, "train")
        assert address.text == address.text.strip()
        assert address.il in address.text or address.ilce in address.text


def test_new_kinds() -> None:
    rng = random.Random(0)
    for kind in ("otel", "yeme", "avm", "cocuk", "dernek", "klinik", "platform", "ulusal", "marka"):
        train = {fake.organization(rng, kind, "train") for _ in range(200)}
        test = {fake.organization(rng, kind, "test") for _ in range(200)}
        assert train and test and not train & test
    text = fill("{KURUM_1.otel}'ne", rng).text
    assert text.split("'")[1] in {"e", "a", "ye", "ya", "ne", "na"}


@pytest.mark.parametrize(
    ("text", "word", "expected"),
    [
        ("Kadıköy'de", "de", True),
        ("Ali ve Can", "ve", True),
        ("N'aber", "aber", True),
        ("Can geldi", "Can", False),
        ("can geldi", "can", False),
        ("O'Connor", "Connor", False),
    ],
)
def test_particles(text: str, word: str, expected: bool) -> None:
    start = text.index(word)
    assert _is_particle(text, start, start + len(word)) is expected
