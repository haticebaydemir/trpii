import pytest

from trpii.dataset.labelstudio import convert_task


def _task(
    text: str, regions: list[tuple[int, int, str, str]], attrs: dict[str, list[str]] | None = None
):
    result = [
        {"id": rid, "type": "labels", "value": {"start": s, "end": e, "text": t, "labels": [lab]}}
        for rid, (s, e, lab, t) in ((f"r{i}", r) for i, r in enumerate(regions))
    ]
    for rid, chosen in (attrs or {}).items():
        result.append({"id": rid, "type": "choices", "value": {"choices": chosen}})
    return {"data": {"id": "t1", "text": text}, "annotations": [{"result": result}]}


def test_basic_and_attrs() -> None:
    text = "TC 12345678901 Ahmet"
    rec = convert_task(
        _task(
            text, [(3, 14, "TCKN", "12345678901"), (15, 20, "KISI", "Ahmet")], {"r0": ["gecersiz"]}
        )
    )
    assert [(s["label"], text[s["start"] : s["end"]]) for s in rec["spans"]] == [
        ("TCKN", "12345678901"),
        ("KISI", "Ahmet"),
    ]
    assert rec["spans"][0]["attrs"] == {"gecersiz": True}
    assert rec["meta"]["guideline_version"] == "1.0"


def test_emoji_utf16_offsets() -> None:
    text = "😊 Ayşe"  # emoji = 2 UTF-16 units, 1 code point
    rec = convert_task(_task(text, [(3, 7, "KISI", "Ayşe")]))
    s = rec["spans"][0]
    assert text[s["start"] : s["end"]] == "Ayşe"


def test_overlap_rejected() -> None:
    with pytest.raises(ValueError, match="overlapping"):
        convert_task(
            _task("Ahmet Yılmaz", [(0, 5, "KISI", "Ahmet"), (0, 12, "KISI", "Ahmet Yılmaz")])
        )


def test_whitespace_rejected() -> None:
    with pytest.raises(ValueError, match="whitespace"):
        convert_task(_task("ad Ahmet ", [(3, 9, "KISI", "Ahmet ")]))


def test_emoji_codepoint_offsets() -> None:
    text = "😊 Ayşe"  # Label Studio 1.23 reports code-point offsets
    rec = convert_task(_task(text, [(2, 6, "KISI", "Ayşe")]))
    s = rec["spans"][0]
    assert text[s["start"] : s["end"]] == "Ayşe"
