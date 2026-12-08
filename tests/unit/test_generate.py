import random

import pytest

from trpii import is_valid_tckn
from trpii.dataset.generate import FillError, _extract_json_array, build_prompt, fill
from trpii.dataset.harmony import harmonize
from trpii.dataset.labelstudio import convert_task, to_tasks


@pytest.mark.parametrize(
    "word,suffix,expected",
    [
        ("Ayşe", "'e", "'ye"),
        ("Ahmet", "'a", "'e"),
        ("Koç", "'den", "'tan"),
        ("Yılmaz", "'in", "'ın"),
        ("Tunç", "'yi", "'u"),
        ("Ali", "'ın", "'nin"),
        ("Kara", "'ın", "'nın"),
        ("Gül", "'de", "'de"),
        ("Burak", "'de", "'ta"),
        ("Zeynep", "'la", "'le"),
        ("Deniz", "'deki", "'deki"),
        ("Kaya", "'dır", "'dır"),  # unknown suffix: unchanged
        ("A.Ş.", "'ye", "'ye"),  # ends with non-letter: unchanged
    ],
)
def test_harmonize(word: str, suffix: str, expected: str) -> None:
    assert harmonize(word, suffix) == expected


def test_fill_spans_and_coref() -> None:
    t = "Sayın {KISI_1}, TC {TCKN_1}. {KISI_1.ad} Hanım'a ilettik. {KURUM_1}'dan arandınız."
    f = fill(t, random.Random(3), "test")
    labels = [s["label"] for s in f.spans]
    assert labels == ["KISI", "TCKN", "KISI", "KURUM"]
    full = f.text[f.spans[0]["start"] : f.spans[0]["end"]]
    first = f.text[f.spans[2]["start"] : f.spans[2]["end"]]
    assert full.startswith(first)
    assert is_valid_tckn(f.text[f.spans[1]["start"] : f.spans[1]["end"]])
    assert "{" not in f.text


def test_fill_suffix_harmonized() -> None:
    for seed in range(50):
        f = fill("{KISI_1.ad}'e söyle", random.Random(seed), "test")
        name = f.text[f.spans[0]["start"] : f.spans[0]["end"]]
        assert f.text == name + harmonize(name, "'e") + " söyle"


def test_fill_rejects_unknown() -> None:
    with pytest.raises(FillError):
        fill("{BILINMEYEN_1}", random.Random(0))
    with pytest.raises(FillError):
        fill("{TCKN_1.ad}", random.Random(0))


def test_extract_json_array() -> None:
    raw = 'İşte:\n```json\n[{"text": "a"}, {"text": "b"}, {"x": 1}]\n```'
    assert [d["text"] for d in _extract_json_array(raw)] == ["a", "b"]


def test_prompt_mentions_types() -> None:
    p = build_prompt("banka", "resmi", 5)
    assert "{KISI_1}" in p and "5 farklı metin" in p


def test_labelstudio_roundtrip() -> None:
    f = fill("Ben {KISI_1} 😊, tel {TELEFON_1}.", random.Random(1), "test")
    rec = {"id": "x", "text": f.text, "spans": f.spans, "meta": {"split": "test"}}
    task = to_tasks([rec])[0]
    task["annotations"] = [{"result": task["predictions"][0]["result"]}]
    for i, r in enumerate(task["annotations"][0]["result"]):
        r["id"] = f"r{i}"
    back = convert_task(task)
    assert [(s["start"], s["end"], s["label"]) for s in back["spans"]] == [
        (s["start"], s["end"], s["label"]) for s in f.spans
    ]
