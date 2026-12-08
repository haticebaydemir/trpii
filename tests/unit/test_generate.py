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
    p = build_prompt("banka", "resmi", 5, random.Random(0))
    assert "{KISI_1}" in p and "5 farklı metin" in p


def test_labelstudio_roundtrip() -> None:
    f = fill("Ben {KISI_1} 😊, tel {TELEFON_1}.", random.Random(1), "test")
    rec = {"id": "x", "text": f.text, "spans": f.spans, "meta": {"split": "test"}}
    task = to_tasks([rec])[0]
    task["annotations"] = [{"result": task["predictions"][0]["result"]}]
    back = convert_task(task)
    assert [(s["start"], s["end"], s["label"]) for s in back["spans"]] == [
        (s["start"], s["end"], s["label"]) for s in f.spans
    ]


def test_gender_from_hitap() -> None:
    from trpii.dataset.names import FEMALE, MALE, UNISEX

    for seed in range(100):
        tpl = [
            "{KISI_1.ad} Bey geldi, {KISI_2} Hanım'a ilettik.",
            "{KISI_1.ad} bey geldi, {KISI_2} hanima ilettik.",
        ]
        f = fill(tpl[seed % 2], random.Random(seed), "test")
        m = f.text[f.spans[0]["start"] : f.spans[0]["end"]]
        w = f.text[f.spans[1]["start"] : f.spans[1]["end"]].rsplit(" ", 1)[0]
        assert all(p in MALE + UNISEX for p in m.split(" ")), m
        assert all(p in FEMALE + UNISEX for p in w.split(" ")), w


def test_style_transforms() -> None:
    for seed in range(30):
        f = fill("{KISI_1} {ADRES_1}", random.Random(seed), "test", style="ascii")
        assert not set(f.text) & set("çğıöşüÇĞİÖŞÜ"), f.text
        g = fill("{KISI_1}'e", random.Random(seed), "test", style="kucuk_harf")
        assert g.text == g.text.lower()


def test_email_from_person() -> None:
    hits = 0
    for seed in range(50):
        f = fill("{KISI_1}: {EPOSTA_1}", random.Random(seed), "test")
        name = f.text[f.spans[0]["start"] : f.spans[0]["end"]].split()[0]
        mail = f.text[f.spans[1]["start"] : f.spans[1]["end"]]
        tr = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
        hits += name.translate(tr).lower()[:3] in mail
    assert hits > 25


def test_prompt_traps_vary() -> None:
    a = build_prompt("banka", "resmi", 5, random.Random(1))
    b = build_prompt("banka", "resmi", 5, random.Random(2))
    assert a != b


def test_kurum_kind() -> None:
    from trpii.dataset.fake import ORG_BY_KIND

    for seed in range(30):
        f = fill("{KURUM_1.banka} ve {KURUM_2.hastane}", random.Random(seed), "test")
        assert f.text[f.spans[0]["start"] : f.spans[0]["end"]] in ORG_BY_KIND["banka"]
        assert f.text[f.spans[1]["start"] : f.spans[1]["end"]] in ORG_BY_KIND["hastane"]
    with pytest.raises(FillError):
        fill("{KURUM_1.uzay}", random.Random(0))
    with pytest.raises(FillError):
        fill("{KISI_1.banka}", random.Random(0))


def test_literal_spans() -> None:
    f = fill(
        "ara [[TELEFON|belirsiz:0850 222 00 00]] ya da {KISI_1}'e yaz, "
        "tc [[TCKN|gecersiz:12345678901]]",
        random.Random(0),
    )
    got = [(f.text[s["start"] : s["end"]], s["label"], s["attrs"]) for s in f.spans]
    assert got[0] == ("0850 222 00 00", "TELEFON", {"belirsiz": True})
    assert got[1][1] == "KISI"
    assert got[2] == ("12345678901", "TCKN", {"gecersiz": True})
    assert "[[" not in f.text


def test_gender_from_kinship() -> None:
    from trpii.dataset.names import FEMALE, MALE, UNISEX

    for seed in range(60):
        f = fill("babam {KISI_1}, annem {KISI_2}", random.Random(seed), "test")
        dad = f.text[f.spans[0]["start"] : f.spans[0]["end"]].rsplit(" ", 1)[0]
        mom = f.text[f.spans[1]["start"] : f.spans[1]["end"]].rsplit(" ", 1)[0]
        assert all(p in MALE + UNISEX for p in dad.split(" ")), dad
        assert all(p in FEMALE + UNISEX for p in mom.split(" ")), mom


def test_labelstudio_attrs_roundtrip() -> None:
    f = fill(
        "tc [[TCKN|gecersiz:12345678901]], [[KISI|kamu|belirsiz:Sezen Aksu]]", random.Random(0)
    )
    rec = {"id": "x", "text": f.text, "spans": f.spans, "meta": {}}
    task = to_tasks([rec])[0]
    task["annotations"] = [{"result": task["predictions"][0]["result"]}]
    back = convert_task(task)
    assert [s["attrs"] for s in back["spans"]] == [
        {"gecersiz": True},
        {"kamu": True, "belirsiz": True},
    ]


def test_run_parallel_and_failure_stop(tmp_path, monkeypatch) -> None:
    import json as _json

    from trpii.dataset import generate as g

    def fake_ok(prompt: str) -> str:
        return _json.dumps(
            [{"text": "Ben {KISI_1}, tel {TELEFON_1}."}, {"text": "Kişisel veri yok."}]
        )

    fake_ok.__name__ = "fake"
    monkeypatch.setitem(g.BACKENDS, "fake", fake_ok)
    out = tmp_path / "o.jsonl"
    written, failed = g.run("fake", calls=12, per_call=2, split="train", seed=1, out=out, workers=4)
    lines = out.read_text(encoding="utf-8").splitlines()
    assert written == 24 == len(lines) and failed == 0
    ids = [_json.loads(x)["id"] for x in lines]
    assert len(set(ids)) == 24

    def fake_bad(prompt: str) -> str:
        raise RuntimeError("usage limit")

    fake_bad.__name__ = "bad"
    monkeypatch.setitem(g.BACKENDS, "bad", fake_bad)
    written, failed = g.run(
        "bad",
        calls=100,
        per_call=2,
        split="train",
        seed=2,
        out=out,
        workers=2,
        max_consecutive_failures=3,
    )
    assert written == 0 and failed < 100 * 2


def test_new_org_kinds_and_kamu_literal() -> None:
    import random as _r

    from trpii.dataset.generate import fill

    f = fill("[[KISI|kamu:Orhan Pamuk]]'un kitabını {KURUM_1.egitim}'ne bağışladım.", _r.Random(3))
    labels = sorted((s["label"], bool(s["attrs"].get("kamu"))) for s in f.spans)
    assert labels == [("KISI", True), ("KURUM", False)]
    assert f.text.startswith("Orhan Pamuk'un")
    for kind in ("yargi", "egitim", "sistem", "market"):
        f = fill(f"{{KURUM_1.{kind}}} ile ilgili.", _r.Random(1))
        assert f.spans[0]["label"] == "KURUM"
