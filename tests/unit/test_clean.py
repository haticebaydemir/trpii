from trpii.dataset.clean import clean, problems
from trpii.dataset.generate import _extract_json_array


def _rec(i: str, tpl: str) -> dict:
    return {"id": i, "text": "", "spans": [], "meta": {"split": "train", "template": tpl}}


def test_problems_flags_literal_pii() -> None:
    assert problems("Merhaba {KISI_1}, numaranız {TELEFON_1} olarak kayıtlı.") == []
    assert problems("Beni 0532 123 45 67 numarasından arayın lütfen.")
    assert problems("Ahmet Yılmaz bugün şubeye geldi ve {IBAN_1} hesabını sordu.")
    assert problems("Ayşe Hanım {TELEFON_1} numarasını verdi.")
    assert problems("Kişisel veri olmayan sıradan bir cümle burada.") == []


def test_clean_dedupes_filters_and_refills() -> None:
    recs = [
        _rec("a", "Sayın {KISI_1}, kargonuz {ADRES_1} adresine gönderildi."),
        _rec("b", "sayın {KISI_1},  kargonuz {ADRES_1} adresine gönderildi."),
        _rec("c", "Beni 0532 123 45 67 numarasından arayın lütfen."),
    ]
    out, stats = clean(recs, refill=3, seed=1)
    assert stats["kept"] == 1 and stats["duplicate"] == 1 and stats["literal_pii"] == 1
    assert len(out) == 4
    assert len({r["text"] for r in out[1:]}) == 3
    for r in out[1:]:
        for s in r["spans"]:
            assert 0 <= s["start"] < s["end"] <= len(r["text"])


def test_extract_tolerates_extra_data_and_jsonl() -> None:
    assert len(_extract_json_array('[{"text": "a"}]\n[{"text": "b"}]')) == 1
    assert len(_extract_json_array('{"text": "a"}\n{"text": "b"}\n')) == 2
