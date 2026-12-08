from trpii.eval.errors import classify


def S(a: int, b: int, lab: str) -> dict:
    return {"start": a, "end": b, "label": lab}


def test_classify_kinds() -> None:
    gold = [S(0, 5, "KISI"), S(10, 15, "KURUM"), S(20, 25, "ADRES"), S(30, 35, "KISI")]
    pred = [S(0, 5, "KISI"), S(10, 13, "KURUM"), S(20, 25, "KURUM"), S(40, 45, "KISI")]
    kinds = sorted(k for k, _, _ in classify(gold, pred))
    assert kinds == ["kacirildi", "sinir", "yanlis_alarm", "yanlis_tur"]
