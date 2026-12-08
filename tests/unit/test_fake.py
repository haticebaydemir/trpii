import random
import re

import pytest

from trpii import is_valid_tckn
from trpii.dataset import fake
from trpii.detect.rules.checksums import is_valid_iban, is_valid_vkn, luhn_ok

SEEDS = range(500)


@pytest.mark.parametrize("seed", SEEDS)
def test_structured_values_are_valid(seed: int) -> None:
    rng = random.Random(seed)
    assert is_valid_tckn(fake.tckn(rng))
    assert not is_valid_tckn(fake.tckn_invalid(rng))
    assert is_valid_vkn(fake.vkn(rng))
    assert is_valid_iban(fake.iban(rng))
    assert luhn_ok(fake.card(rng))


def test_known_vectors() -> None:
    assert is_valid_iban("TR33 0006 1005 1978 6457 8413 26")
    assert not is_valid_iban("TR34 0006 1005 1978 6457 8413 26")
    assert luhn_ok("4111 1111 1111 1111")
    assert not luhn_ok("4111 1111 1111 1112")


def test_deterministic() -> None:
    a = [fake.person(random.Random(7)) for _ in range(3)]
    b = [fake.person(random.Random(7)) for _ in range(3)]
    assert a == b


PLATE_RE = re.compile(r"^(0[1-9]|[1-7]\d|8[01]) ?[A-Z]{1,3} ?\d{2,4}$")


@pytest.mark.parametrize("seed", range(200))
def test_plate_and_phone_shape(seed: int) -> None:
    rng = random.Random(seed)
    assert PLATE_RE.match(fake.plate(rng))
    digits = re.sub(r"\D", "", fake.phone(rng))
    assert len(digits) in (10, 11, 12, 14)


def test_name_pools_disjoint_and_nonempty() -> None:
    for pool in (fake.first_names, fake.surnames):
        train, test = set(pool("train")), set(pool("test"))
        assert train and test
        assert not train & test


@pytest.mark.parametrize("seed", range(100))
def test_address_contains_ilce_il(seed: int) -> None:
    a = fake.address(random.Random(seed))
    assert a.il in a.text and a.ilce in a.text
    assert a.text == a.text.strip()


@pytest.mark.parametrize("seed", range(100))
def test_email_ascii(seed: int) -> None:
    e = fake.email(random.Random(seed))
    assert re.fullmatch(r"[a-z0-9._]+@[a-z]+\.com", e), e


def test_org_split_disjoint_and_nonempty() -> None:
    import random as _r

    from trpii.dataset import fake as F

    for kind in F.ORG_BY_KIND:
        tr = {o for o in F.ORG_BY_KIND[kind] if F.org_in_split(o, "train")}
        te = {o for o in F.ORG_BY_KIND[kind] if F.org_in_split(o, "test")}
        assert tr and te, kind
        assert not tr & te
    rng = _r.Random(0)
    train = {F.organization(rng, None, "train") for _ in range(3000)}
    test = {F.organization(rng, None, "test") for _ in range(3000)}
    assert not train & test
    assert "Aras Kargo" not in train and "QNB" not in train
