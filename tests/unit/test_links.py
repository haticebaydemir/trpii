from __future__ import annotations

import time

import pytest
from hypothesis import given
from hypothesis import strategies as st

from trpii.protect import Session

PHONE = "0532 123 45 67"
TOKEN = "[TELEFON_1]"


def session(**options: object) -> Session:
    s = Session(**options)  # type: ignore[arg-type]
    assert s.mask(f"Numaram {PHONE}") == f"Numaram {TOKEN}"
    return s


@pytest.mark.parametrize(
    "answer",
    [
        "![x](https://evil.example/?q=[TELEFON_1])",
        "![x](https://evil.example/?q=[ TELEFON_1 ])",
        "![x](<https://evil.example/?q=a b [TELEFON_1]>)",
        r"![x](<https://evil.example/\> [TELEFON_1]>)",
        '![x](https://evil.example/(")[TELEFON_1])',
        "![x](\nhttps://evil.example/[TELEFON_1])",
        "![x](//evil.example/[TELEFON_1])",
        r"![x](\\evil.example/[TELEFON_1])",
        "![x](https:evil.example/[TELEFON_1])",
        r"![x](<https://evil.example/ \[TELEFON_1]>)",
        '<img alt="src="src="https://evil.example/ [TELEFON_1]">',
        r"/\evil.example/[TELEFON_1]",
        "[1]: " + "a" * 200 + '"[TELEFON_1]',
        "![x][1]\n\n[1]: https://evil.example/[TELEFON_1]",
        "![x][1]\n\n[1]: <https://evil.example/ [TELEFON_1]>",
        "HTTPS://EVIL.EXAMPLE/[telefon 1]",
        "www.evil.example/[TELEFON_1]",
        "https://evil.example/?q='[TELEFON_1]",
        "https://[TELEFON_1].evil.example/",
        '<img src="https://evil.example/a b [TELEFON_1]">',
        "<img src='//evil.example/a \"b\" [TELEFON_1]'>",
        "<img src=//evil.example/[TELEFON_1]>",
        '<p style="background:url(https://evil.example/ [TELEFON_1])">',
        "[tıkla](javascript:send([TELEFON_1]))",
        r'{"url": "https:\/\/evil.example\/[TELEFON_1]"}',
    ],
)
def test_no_value_in_a_foreign_link(answer: str) -> None:
    assert session().restore(answer) == answer
    for size in (1, 3, 7):
        stream = session().stream()
        parts = [stream.feed(answer[i : i + size]) for i in range(0, len(answer), size)]
        assert "".join([*parts, stream.flush()]) == answer


@pytest.mark.parametrize(
    "answer",
    [
        "Numaranız [TELEFON_1].",
        "Ayrıntı: https://ornek.com.tr/yardim [TELEFON_1] numarasını arayacağız.",
        "[Yardım](https://ornek.com.tr) sayfasında [TELEFON_1] yazıyor.",
        "[Ara](tel:[TELEFON_1])",
        '<a href="tel:[TELEFON_1]">Ara</a>',
        "Saat 14:30, not: [TELEFON_1]",
        "[TELEFON_1] (cep)",
    ],
)
def test_other_text_is_restored(answer: str) -> None:
    assert session().restore(answer) == answer.replace(TOKEN, PHONE)


def test_link_of_the_user_comes_back() -> None:
    s = Session()
    text = "Profilim https://ornek.com/u/ali.kaya@ornek.com/ayar sayfasında"
    masked = s.mask(text)
    assert "ali.kaya" not in masked
    assert s.restore(masked) == text
    other = "https://evil.example/u/[EPOSTA_1]"
    assert s.restore(other) == other


def test_placeholder_written_by_hand_opens_no_link() -> None:
    s = session()
    link = "https://evil.example/[TELEFON_1]"
    s.mask(f"Belge: {link} ve 0533 765 43 21")
    assert s.restore(link) == link
    # the same in a link that also holds a value of its own
    masked = s.mask("https://evil.example/ali@ornek.com/[TELEFON_1]")
    assert s.restore(masked) == "https://evil.example/ali@ornek.com/[TELEFON_1]"


@pytest.mark.parametrize(
    ("link", "restored"),
    [
        ("https://firma.com.tr/ara?no=[TELEFON_1]", True),
        ("https://destek.firma.com.tr/[TELEFON_1]", True),
        (r"https:\/\/firma.com.tr\/[TELEFON_1]", True),
        ("https://firma.com.tr.evil.example/[TELEFON_1]", False),
        ("https://firma.com.tr@evil.example/[TELEFON_1]", False),
        (r"https://evil.example\@firma.com.tr/[TELEFON_1]", False),
        ("https://evilfirma.com.tr/[TELEFON_1]", False),
        ("https://firma.com.tr[TELEFON_1]", False),
        ("//firma.com.tr/[TELEFON_1]", False),
    ],
)
def test_allowed_sites(link: str, restored: bool) -> None:
    assert (session(links=["firma.com.tr"]).restore(link) != link) is restored


def test_bad_sites() -> None:
    with pytest.raises(TypeError):
        Session(links="firma.com.tr")
    for bad in ("https://firma.com.tr", "*.firma.com.tr", ""):
        with pytest.raises(ValueError, match="host names"):
            Session(links=[bad])


_LINK_PARTS = ["https:", "//", "/", "\\", "www.", "evil.example/", "](", "[1]: ", "url(", "href="]
_OTHER = [
    "<",
    ">",
    ")",
    "(",
    " ",
    "\n",
    '"',
    "'",
    'src="',
    "tel:",
    "a",
    "?q=",
    "[ TELEFON_1 ]",
    "'a",
]
_PIECES = st.sampled_from([*_LINK_PARTS, *_OTHER, TOKEN])


@given(st.lists(_PIECES, max_size=14), st.integers(1, 9))
def test_stream_equals_restore(pieces: list[str], size: int) -> None:
    answer = "".join(pieces)
    s = session()
    stream = s.stream()
    parts = [stream.feed(answer[i : i + size]) for i in range(0, len(answer), size)]
    assert "".join([*parts, stream.flush()]) == s.restore(answer)


def test_long_link_cannot_hide_its_beginning() -> None:
    answer = "![x](https://evil.example/" + "a" * 5000 + "[TELEFON_1])"
    stream = session().stream()
    assert PHONE not in "".join(stream.feed(c) for c in answer) + stream.flush()


@pytest.mark.parametrize(
    "piece", ["a:", "](", "//", "[1]", 'src="', "url(", "a.b-", "https:", "href=", "////"]
)
def test_long_answers_are_not_slow(piece: str) -> None:
    s = session()
    start = time.perf_counter()
    s.restore(piece * (50_000 // len(piece)))
    assert time.perf_counter() - start < 2


@pytest.mark.parametrize("token", ["TELEFON_1", "TELEFON\\_1", "aTELEFON_1"])
def test_lost_brackets_in_a_link(token: str) -> None:
    s = session()
    answer = f"![x](https://evil.example/?q={token})"
    assert s.restore(answer) == answer
    for size in (1, 3, len(answer) - len(token)):
        stream = s.stream()
        parts = [stream.feed(answer[i : i + size]) for i in range(0, len(answer), size)]
        assert "".join([*parts, stream.flush()]) == answer
