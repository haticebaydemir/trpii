from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from trpii.eval import sensitivity
from trpii.model.bio import TAGS
from trpii.model.infer import _Detector, _whole_words
from trpii.types import Span

np = pytest.importorskip("numpy")

TEXT = "Dün Ayşenur geldi"
OFFSETS = [(0, 0), (0, 3), (4, 8), (8, 11), (12, 17), (0, 0)]


class Fake(_Detector):
    """Unsure about "Ayşe" (0.3 personal), and sure that the rest is not personal."""

    def probabilities(self, text: str) -> tuple[Any, Any]:
        window = np.zeros((len(OFFSETS), len(TAGS)))
        window[:, TAGS.index("O")] = 1.0
        window[2, TAGS.index("O")] = 0.6
        window[2, TAGS.index("B-KISI")] = 0.2
        window[2, TAGS.index("B-KURUM")] = 0.1
        window[2, TAGS.index("B-TCKN")] = 0.1  # rules find these, so it does not count
        return [OFFSETS], [window]


@pytest.mark.parametrize(
    ("threshold", "found"),
    [(None, []), (0.5, []), (0.35, []), (0.25, ["Ayşenur"])],
)
def test_threshold(threshold: float | None, found: list[str]) -> None:
    model = Fake()
    model.threshold = threshold
    spans = model.predict_spans(TEXT)
    assert [TEXT[s["start"] : s["end"]] for s in spans] == found
    assert all(s["label"] == "KISI" for s in spans)


def test_whole_words() -> None:
    text = "Ayşenur'a sor"
    spans = [
        {"start": 0, "end": 2, "label": "KISI", "score": 1.0},
        {"start": 4, "end": 7, "label": "KISI", "score": 1.0},
    ]
    assert [(s["start"], s["end"]) for s in _whole_words(text, spans)] == [(0, 7)]


def test_needless() -> None:
    item = {"text": "Ayşe dün geldi mi", "spans": [{"start": 0, "end": 4}]}
    found = [Span(0, 8, "KISI", 1.0, "test")]
    assert sensitivity.needless(lambda _: found, [item]) == 250


def test_main(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sensitivity, "load_model", lambda _path: Fake())
    gold = {"id": "1", "text": TEXT, "spans": [{"start": 4, "end": 11, "label": "KISI"}]}
    (tmp_path / "gold.jsonl").write_text(json.dumps(gold), encoding="utf-8")
    line = {**gold, "dialog": "a-1", "scenario": "a"}
    line["spans"] = [{"start": 4, "end": 11, "label": "PERSON"}]
    for name in ("yazi_dev", "konusma_dev"):
        (tmp_path / f"{name}.jsonl").write_text(json.dumps(line), encoding="utf-8")
    out = tmp_path / "out.md"
    args = [str(tmp_path / "gold.jsonl"), "--external", str(tmp_path), "--model", "x"]
    assert sensitivity.main([*args, "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "| yok (şimdiki) | 0.000 | 1.000 | 0.0 |" in text
    assert "| 0.2 | 1.000 | 0.000 | 0.0 |" in text
    assert "| 0.2 | 1.000 | 1.000 | 0.0 |" in text
