from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from trpii.eval import final
from trpii.pipeline import build_detector

TEXT = "Numaram 0532 123 45 67, arayın."
SPAN = {"start": 8, "end": 22, "label": "TELEFON"}


def write(path: Path, *items: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(x) + "\n" for x in items), encoding="utf-8")


def test_final(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(final, "build_detector", lambda m, speech=False: build_detector())
    for name in final.TESTS.values():
        write(tmp_path / "reviewed" / name, {"id": "1", "text": TEXT, "spans": [SPAN]})
    item = {"id": "1", "line": "temiz", "text": TEXT, "spans": [SPAN]}
    write(tmp_path / "speech" / "items.jsonl", item)
    write(tmp_path / "speech" / "transcripts.jsonl", {"id": "1", "text": TEXT})
    turn = {
        "scenario": "banka",
        "dialog": "d1",
        "text": TEXT,
        "spans": [{**SPAN, "label": "PHONE"}],
    }
    for name in ("yazi", "konusma"):
        write(tmp_path / "dialogs" / f"{name}_final.jsonl", turn)

    out = tmp_path / "final.md"
    args = ["--tests", str(tmp_path / "reviewed"), "--speech", str(tmp_path / "speech")]
    args += ["--dialogs", str(tmp_path / "dialogs"), "--out", str(out), "--small", str(tmp_path)]
    args += ["--model", str(tmp_path)] * 3
    assert final.main([*args, "--model", "yok"]) == 1  # before anything is measured
    assert not out.exists()
    assert final.main(args) == 0
    text = out.read_text(encoding="utf-8")
    assert "| micro F1 ↑ | 1.000 ± 0.000 | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] |" in text
    assert "| tam maskelenen, yazılı ↑ | 1.000 ± 0.000 |" in text
    assert "0532" not in text  # no example is shown
    assert final.main(args) == 1  # only once


def test_mean_is_over_the_seeds_only() -> None:
    rows = [(0.8, 0.7, 0.9), (0.9, 0.8, 1.0), (0.1, 0.0, 0.2)]
    line = final.table({"x": rows}, seeds=2, small=True).splitlines()[-1]
    assert line == "| x | 0.850 ± 0.071 | 0.800 [0.700, 0.900] | 0.100 [0.000, 0.200] |"
