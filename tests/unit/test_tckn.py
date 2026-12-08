import pytest

from trpii import is_valid_tckn


@pytest.mark.parametrize("value", ["10000000146"])
def test_valid(value: str) -> None:
    assert is_valid_tckn(value)


@pytest.mark.parametrize(
    "value", ["10000000147", "00000000146", "1000000014", "1000000014a", "", "12345678901"]
)
def test_invalid(value: str) -> None:
    assert not is_valid_tckn(value)
