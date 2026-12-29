from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from trpii.dataset import names
from trpii.eval.fairness import BASE, FORMS, NAMES, SENTENCES, SURNAMES, cases, difference, report
from trpii.normalize.fold import fold
from trpii.types import Span

ALL = [n for pools in NAMES.values() for pool in pools for n in pool.split()]


def test_names_are_new_and_groups_equal() -> None:
    known = {fold(n) for n in [*names.MALE, *names.FEMALE, *names.UNISEX, *names.SURNAMES]}
    assert not known & {fold(n) for n in [*ALL, *SURNAMES]}
    assert len(ALL) == len(set(ALL))
    assert {len(pool.split()) for pools in NAMES.values() for pool in pools} == {12}
    # nor in the templates written for training
    path = Path(__file__).parents[2] / "data" / "templates" / "train_dialog.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines()
    templates = {json.loads(line)["meta"]["template"] for line in lines}
    assert not templates & set(SENTENCES)


def test_every_name_stands_in_the_same_sentences() -> None:
    all_cases = list(cases())
    assert len(all_cases) == len(ALL) * len(FORMS) * len(SENTENCES)
    assert len(set(Counter((c.group, c.form) for c in all_cases).values())) == 1
    for c in all_cases:
        assert fold(c.text[c.start : c.end]).startswith(fold(c.name))
        assert "{" not in c.text
    texts = {c.text for c in all_cases}
    assert "Dosyayı Selin'e ilettim, cevap bekliyorum." in texts
    assert "Sabah Rima'yı aradım ama telefonu kapalıydı." in texts
    assert any(t.startswith("irina ") for t in texts) and not any("ırina" in t for t in texts)


def test_report_shows_an_unfair_detector() -> None:
    kurdish = {fold(n) for pool in NAMES["Kürtçe"] for n in pool.split()}
    where = {c.text: c for c in cases()}

    def detector(text: str) -> list[Span]:
        c = where[text]
        return [] if fold(c.name) in kurdish else [Span(c.start, c.end, "KISI", 1.0, "test")]

    rows = {line.split(" | ")[0].strip("| "): line for line in report(detector).splitlines()}
    assert "-1.000 [-1.000, -1.000]" in rows["Kürtçe"]
    assert "+0.000 [+0.000, +0.000]" in rows["eski kuşak"]
    assert rows[BASE].count("1.000") == len(FORMS) + 3


def test_difference() -> None:
    d, low, high = difference({"a": 1.0, "b": 0.5}, {"c": 1.0, "d": 1.0})
    assert d == -0.25 and low == -0.5 and high == 0.0
