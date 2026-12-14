"""Organisation pools are large enough per split and never leak into train."""

import random

import pytest

from trpii.dataset import fake
from trpii.dataset.clean import _merge_adjacent_kisi, problems


@pytest.mark.parametrize("kind", sorted(fake.ORG_BY_KIND))
def test_every_kind_has_orgs_in_every_split(kind):
    orgs = fake.ORG_BY_KIND[kind]
    for split in ("train", "dev", "test"):
        assert any(fake.org_in_split(o, split) for o in orgs), (kind, split)


@pytest.mark.parametrize("kind", sorted(fake.ORG_BY_KIND))
def test_train_orgs_never_in_dev_or_test(kind):
    for o in fake.ORG_BY_KIND[kind]:
        if fake.org_in_split(o, "train"):
            assert not fake.org_in_split(o, "dev") and not fake.org_in_split(o, "test"), o


def test_frozen_test_orgs_stay_out_of_train():
    for o in fake._TEST_ORGS:
        assert not fake.org_in_split(o, "train"), o


def test_organization_draws_from_split():
    rng = random.Random(0)
    for _ in range(200):
        o = fake.organization(rng, split="train")
        assert fake.org_in_split(o, "train"), o


def test_literal_local_org_is_flagged():
    assert any(
        "literal KURUM" in p
        for p in problems("Antalya Valiliği'ne dilekçe verdim, {KISI_1} biliyor.")
    )


def test_merge_adjacent_kisi_spans():
    text = "Sayın ismail avcı ve ayşe kaya geldi"
    spans = [
        {"start": 6, "end": 12, "label": "KISI", "attrs": {}},
        {"start": 13, "end": 17, "label": "KISI", "attrs": {}},
        {"start": 21, "end": 25, "label": "KISI", "attrs": {}},
        {"start": 26, "end": 30, "label": "KISI", "attrs": {}},
    ]
    got = [text[s["start"] : s["end"]] for s in _merge_adjacent_kisi(text, spans)]
    assert got == ["ismail avcı", "ayşe kaya"]


def test_merge_keeps_other_labels_apart():
    text = "furkan aras kargo"
    spans = [
        {"start": 0, "end": 6, "label": "KISI", "attrs": {}},
        {"start": 7, "end": 17, "label": "KURUM", "attrs": {}},
    ]
    assert _merge_adjacent_kisi(text, spans) == spans
