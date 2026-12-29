from __future__ import annotations

from itertools import pairwise

import pytest
from hypothesis import given
from hypothesis import strategies as st

from trpii.resolve.merge import PRIORITY, resolve
from trpii.types import Span


def span(text: str, value: str, label: str) -> Span:
    start = text.index(value)
    return Span(start, start + len(value), label, 0.9, "test")


@pytest.mark.parametrize(
    ("text", "found", "expected"),
    [
        (
            "Ahmet Yılmaz Holding",
            [("Ahmet Yılmaz", "KISI"), ("Yılmaz Holding", "KURUM")],
            [("KISI", "Ahmet"), ("KURUM", "Yılmaz Holding")],
        ),
        (
            "Gül Sok. 5, TC 10000000146, Antalya",
            [("Gül Sok. 5, TC 10000000146, Antalya", "ADRES"), ("10000000146", "TCKN")],
            [("ADRES", "Gül Sok. 5, TC"), ("TCKN", "10000000146"), ("ADRES", "Antalya")],
        ),
        (
            "ali.kaya@ornek.com",
            [("ali.kaya", "KISI"), ("ali.kaya@ornek.com", "EPOSTA")],
            [("EPOSTA", "ali.kaya@ornek.com")],
        ),
    ],
)
def test_rest_is_kept(
    text: str, found: list[tuple[str, str]], expected: list[tuple[str, str]]
) -> None:
    spans = resolve([span(text, v, label) for v, label in found], text)
    assert [(s.label, text[s.start : s.end]) for s in spans] == expected


_SPAN = st.builds(
    lambda a, n, label: Span(a, a + n, label, 0.5, "test"),
    st.integers(0, 30),
    st.integers(1, 12),
    st.sampled_from(sorted(PRIORITY)),
)


@given(st.lists(_SPAN, max_size=12), st.text(alphabet="ab 1.", min_size=45, max_size=45))
def test_no_overlap_and_never_less(spans: list[Span], text: str) -> None:
    plain, cut = resolve(spans), resolve(spans, text)
    for out in (plain, cut):
        assert all(x.end <= y.start for x, y in pairwise(out))
    covered = {i for s in cut for i in range(s.start, s.end)}
    assert covered >= {i for s in plain for i in range(s.start, s.end) if text[i].isalnum()}
