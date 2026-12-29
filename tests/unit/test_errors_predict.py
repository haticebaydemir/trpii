from __future__ import annotations

from trpii.eval.errors import classify, predict
from trpii.pipeline import build_detector


def test_predict_and_classify() -> None:
    text = "Numaram 0532 123 45 67, sipariş 12."
    start = text.index("0532")
    gold = [{"start": start, "end": start + 14, "label": "TELEFON"}]
    pred = predict([{"id": "a", "text": text}], build_detector())["a"]["spans"]
    assert classify(gold, pred) == []
    assert [k for k, _, _ in classify([], pred)] == ["yanlis_alarm"]
    assert [k for k, _, _ in classify(gold, [])] == ["kacirildi"]
