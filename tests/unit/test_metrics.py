import pytest

from trpii.eval.metrics import evaluate

T = "Ahmet Yılmaz TC 10000000146 tel 0532 123 45 67"


def rec(spans):
    return {
        "id": "a",
        "text": T,
        "spans": [{"start": s, "end": e, "label": lab, "attrs": {}} for s, e, lab in spans],
    }


GOLD = rec([(0, 12, "KISI"), (16, 27, "TCKN"), (32, 46, "TELEFON")])


def test_perfect() -> None:
    r = evaluate([GOLD], [GOLD], bootstrap=0)
    assert r["micro_exact"].f1 == 1.0 and r["char_recall"] == 1.0 and r["doc_leak"] == 0.0


def test_boundary_error_counts_in_overlap_only() -> None:
    pred = rec([(0, 5, "KISI"), (16, 27, "TCKN"), (32, 46, "TELEFON")])
    r = evaluate([GOLD], [pred], bootstrap=0)
    assert r["micro_exact"].tp == 2 and r["micro_exact"].fp == 1 and r["micro_exact"].fn == 1
    assert r["micro_overlap"].f1 == 1.0
    assert r["doc_leak"] == 1.0  # "Yılmaz" not masked
    assert r["char_recall"] == pytest.approx((5 + 11 + 14) / (12 + 11 + 14))


def test_typeless_ignores_label() -> None:
    pred = rec([(0, 12, "KURUM"), (16, 27, "TCKN"), (32, 46, "TELEFON")])
    r = evaluate([GOLD], [pred], bootstrap=0)
    assert r["typeless"].f1 == 1.0 and r["micro_exact"].tp == 2


def test_drop_attrs_ignores_predictions_on_dropped_spans() -> None:
    g = rec([(0, 12, "KISI"), (16, 27, "TCKN")])
    g["spans"][1]["attrs"] = {"gecersiz": True}
    p = rec([(0, 12, "KISI"), (16, 27, "TCKN")])
    r = evaluate([g], [p], drop_attrs=("gecersiz",), bootstrap=0)
    assert r["micro_exact"].tp == 1 and r["micro_exact"].fp == 0


def test_bootstrap_ci_contains_point() -> None:
    golds = [{**GOLD, "id": str(i)} for i in range(20)]
    preds = [
        {**rec([(0, 12, "KISI")]), "id": str(i)} if i % 2 else {**GOLD, "id": str(i)}
        for i in range(20)
    ]
    r = evaluate(golds, preds, bootstrap=200)
    lo, hi = r["ci"]["micro_exact_f1"]
    assert lo <= r["micro_exact"].f1 <= hi


def test_missing_prediction_raises() -> None:
    with pytest.raises(ValueError):
        evaluate([GOLD], [], bootstrap=0)
