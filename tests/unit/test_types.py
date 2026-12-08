import pytest

from trpii import Span


def test_span_ok() -> None:
    s = Span(0, 5, "KISI", 0.9, "model")
    assert s.end - s.start == 5


@pytest.mark.parametrize("start,end", [(5, 5), (6, 5), (-1, 3)])
def test_span_bad_offsets(start: int, end: int) -> None:
    with pytest.raises(ValueError):
        Span(start, end, "KISI", 0.9, "model")
