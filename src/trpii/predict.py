"""Run the trpii detector over a JSONL file (uses only each record's text).

kullanım: python -m trpii.predict <girdi.jsonl> <tahmin.jsonl> [--model models/berturk-v1]

With --model, the model's KISI/KURUM/ADRES spans are added to the rule spans and
overlaps are resolved by label priority (rules win on structured types).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from trpii.detect import detect
from trpii.resolve.merge import resolve
from trpii.types import Span


def _detect(text: str, model: object | None) -> list[Span]:
    spans = detect(text)
    if model is not None:
        spans = resolve(spans + model.detect(text))  # type: ignore[attr-defined]
    return spans


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    model_path = None
    if "--model" in args:
        i = args.index("--model")
        model_path = args[i + 1]
        del args[i : i + 2]
    if len(args) != 2:
        print(__doc__)
        return 2
    model = None
    if model_path:
        from trpii.model.infer import ModelDetector

        model = ModelDetector(model_path)
    lines = Path(args[0]).read_text(encoding="utf-8").splitlines()
    out = []
    for line in lines:
        if not line.strip():
            continue
        rec = json.loads(line)
        spans = [
            {"start": s.start, "end": s.end, "label": s.label, "attrs": {}, "score": s.score}
            for s in _detect(rec["text"], model)
        ]
        out.append(
            json.dumps({"id": rec["id"], "text": rec["text"], "spans": spans}, ensure_ascii=False)
        )
    Path(args[1]).write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{len(out)} kayıt için tahmin yazıldı: {args[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
