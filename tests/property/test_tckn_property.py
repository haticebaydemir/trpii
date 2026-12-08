from hypothesis import given
from hypothesis import strategies as st

from trpii import is_valid_tckn


@given(st.text(max_size=20))
def test_never_crashes(s: str) -> None:
    assert isinstance(is_valid_tckn(s), bool)
