"""Convert a Label Studio JSON export into trpii JSONL records.

Depending on version, Label Studio reports offsets either in code points (as Python does)
or in UTF-16 code units (as JavaScript does). The two differ only after characters outside
the BMP (most emoji). Each span is resolved by trying code points first, then UTF-16, and
is accepted only if the resolved slice equals the text Label Studio says it covers.
"""

from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path
from typing import Any

ATTRS = ("gecersiz", "kamu", "belirsiz", "kismi")


def _utf16_to_cp(text: str) -> dict[int, int]:
    """Map every UTF-16 offset that falls on a code-point boundary to its code-point index."""
    mapping: dict[int, int] = {}
    u16 = 0
    for cp, ch in enumerate(text):
        mapping[u16] = cp
        u16 += 2 if ord(ch) > 0xFFFF else 1
    mapping[u16] = len(text)
    return mapping


def convert_task(task: dict[str, Any], guideline_version: str = "1.0") -> dict[str, Any]:
    data = task["data"]
    text: str = data["text"]
    annotations = [a for a in task.get("annotations", []) if not a.get("was_cancelled")]
    if not annotations:
        raise ValueError(f"task {data.get('id')} has no annotation")
    result = annotations[-1]["result"]  # last (most recent) annotation wins

    attrs_by_region: dict[str, list[str]] = {}
    for r in result:
        if r.get("type") == "choices":
            attrs_by_region[r["id"]] = r["value"]["choices"]

    to_cp = _utf16_to_cp(text)
    spans = []
    for r in result:
        if r.get("type") != "labels":
            continue
        v = r["value"]
        start, end = v["start"], v["end"]
        if text[start:end] != v["text"] and v["start"] in to_cp and v["end"] in to_cp:
            start, end = to_cp[v["start"]], to_cp[v["end"]]
        if text[start:end] != v["text"]:
            raise ValueError(
                f"offset mismatch in {data.get('id')}: {text[start:end]!r} != {v['text']!r}"
            )
        if text[start:end] != text[start:end].strip():
            raise ValueError(
                f"span has leading/trailing whitespace in {data.get('id')}: {v['text']!r}"
            )
        chosen = attrs_by_region.get(r["id"], [])
        spans.append(
            {
                "start": start,
                "end": end,
                "label": v["labels"][0],
                "attrs": {a: True for a in ATTRS if a in chosen},
            }
        )
    spans.sort(key=lambda s: (s["start"], s["end"]))
    for a, b in itertools.pairwise(spans):
        if b["start"] < a["end"]:
            raise ValueError(f"overlapping spans in {data.get('id')}: {a} / {b}")

    meta = {k: v for k, v in data.items() if k not in ("id", "text")}
    meta.setdefault("guideline_version", guideline_version)
    return {"id": data.get("id", str(task.get("id"))), "text": text, "spans": spans, "meta": meta}


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 2:
        print("kullanım: python -m trpii.dataset.labelstudio <export.json> <cikti.jsonl>")
        return 2
    tasks = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    errors = 0
    with Path(args[1]).open("w", encoding="utf-8") as out:
        for task in tasks:
            try:
                rec = convert_task(task)
            except ValueError as e:
                errors += 1
                print(f"HATA: {e}", file=sys.stderr)
                continue
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"{len(tasks) - errors} örnek yazıldı, {errors} hata")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())


def to_tasks(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """trpii records -> Label Studio tasks with pre-annotations (code-point offsets).

    Span attributes are emitted as per-region `choices` results that share the region id,
    so they show up (and can be edited) in Label Studio and survive the round trip.
    """
    tasks = []
    for n, rec in enumerate(records):
        result: list[dict[str, Any]] = []
        for i, s in enumerate(rec["spans"]):
            rid = f"p{n}_{i}"
            value = {
                "start": s["start"],
                "end": s["end"],
                "text": rec["text"][s["start"] : s["end"]],
            }
            result.append(
                {
                    "id": rid,
                    "from_name": "label",
                    "to_name": "text",
                    "type": "labels",
                    "value": {**value, "labels": [s["label"]]},
                }
            )
            chosen = [a for a in ATTRS if s.get("attrs", {}).get(a)]
            if chosen:
                result.append(
                    {
                        "id": rid,
                        "from_name": "attrs",
                        "to_name": "text",
                        "type": "choices",
                        "value": {**value, "choices": chosen},
                    }
                )
        meta = {k: v for k, v in rec.get("meta", {}).items() if not isinstance(v, (dict, list))}
        tasks.append(
            {
                "data": {"id": rec["id"], "text": rec["text"], **meta},
                "predictions": [{"model_version": meta.get("source", "gen"), "result": result}],
            }
        )
    return tasks
