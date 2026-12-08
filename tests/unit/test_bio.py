import re

from hypothesis import given
from hypothesis import strategies as st

from trpii.model.bio import IGNORE, TAG2ID, TAGS, spans_from_tags, tags_for, trim
from trpii.model.train import group_key, split_by_template


def _ws_offsets(text: str) -> list[tuple[int, int]]:
    """Whitespace/punctuation 'tokenizer' with [CLS]/[SEP]-style empty offsets."""
    return [(0, 0), *((m.start(), m.end()) for m in re.finditer(r"\w+|[^\w\s]", text)), (0, 0)]


def test_tags_basic() -> None:
    text = "Sayın Ali Veli Kaya, Ziraat Bankası'na gidin."
    spans = [
        {"start": 6, "end": 19, "label": "KISI"},
        {"start": 21, "end": 35, "label": "KURUM"},
    ]
    offs = _ws_offsets(text)
    tags = [TAGS[t] if t != IGNORE else "-" for t in tags_for(offs, spans)]
    assert tags[:8] == ["-", "O", "B-KISI", "I-KISI", "I-KISI", "O", "B-KURUM", "I-KURUM"]
    assert tags[-1] == "-"


def test_adjacent_same_label_spans_get_new_b() -> None:
    spans = [{"start": 0, "end": 3, "label": "KISI"}, {"start": 4, "end": 8, "label": "KISI"}]
    offs = [(0, 3), (4, 8)]
    assert tags_for(offs, spans) == [TAG2ID["B-KISI"], TAG2ID["B-KISI"]]
    assert len(spans_from_tags(offs, tags_for(offs, spans))) == 2


def test_lenient_decoding_and_trim() -> None:
    offs = [(0, 3), (3, 4), (5, 9)]
    tags = [TAG2ID["I-KISI"], TAG2ID["I-KISI"], TAG2ID["B-ADRES"]]
    sp = trim("Ali, Muğla", spans_from_tags(offs, tags, [0.9, 0.7, 0.5]))
    assert [(s["start"], s["end"], s["label"]) for s in sp] == [(0, 3, "KISI"), (5, 10, "ADRES")]
    assert abs(sp[0]["score"] - 0.8) < 1e-9


words = st.lists(
    st.sampled_from(["Ali", "Kaya", "bugün", "Ankara", "geldi", ",", "TR12"]),
    min_size=1,
    max_size=12,
)


@given(words, st.data())
def test_roundtrip_word_aligned(ws: list[str], data: st.DataObject) -> None:
    text = " ".join(ws)
    offs = _ws_offsets(text)
    real = [o for o in offs if o[0] != o[1]]
    # random non-overlapping word-aligned spans
    spans, i = [], 0
    while i < len(real):
        if data.draw(st.booleans()):
            j = data.draw(st.integers(i, min(i + 2, len(real) - 1)))
            lab = data.draw(st.sampled_from(["KISI", "ADRES", "IBAN"]))
            spans.append({"start": real[i][0], "end": real[j][1], "label": lab})
            i = j + 1
        else:
            i += 1
    got = spans_from_tags(offs, tags_for(offs, spans))
    assert [(s["start"], s["end"], s["label"]) for s in got] == [
        (s["start"], s["end"], s["label"]) for s in spans
    ]


def test_split_keeps_template_copies_together() -> None:
    recs = [
        {"id": f"{t}-{k}", "text": f"x{k}", "spans": [], "meta": {"template": f"şablon {t}"}}
        for t in range(30)
        for k in range(5)
    ]
    train, val = split_by_template(recs, 0.2, seed=0)
    assert len(train) + len(val) == 150 and len(val) == 30
    assert not {group_key(r) for r in train} & {group_key(r) for r in val}


def test_trim_expands_to_word_and_strips_punct() -> None:
    text = "hasta hêvî layla soylu, adres: , Fatih mah. 12"
    spans = [{"start": 6, "end": 7, "label": "KISI"}, {"start": 30, "end": 46, "label": "ADRES"}]
    got = [(text[s["start"] : s["end"]], s["label"]) for s in trim(text, spans)]
    assert got == [("hêvî", "KISI"), ("Fatih mah. 12", "ADRES")]


def test_trim_keeps_apostrophe_suffix_out_and_merges() -> None:
    text = "Kepez Belediyesi'ne gittim"
    spans = [{"start": 0, "end": 7, "label": "KURUM"}, {"start": 6, "end": 16, "label": "KURUM"}]
    got = trim(text, spans)
    assert [(s["start"], s["end"]) for s in got] == [(0, 16)]
