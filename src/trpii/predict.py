"""Run the trpii detector over a JSONL file (uses only each record's text).

kullanım: python -m trpii.predict <girdi.jsonl> <tahmin.jsonl>
              [--model models/berturk-v1] [--no-lexicon]

With --model, the model's KISI/KURUM/ADRES spans are added to the rule spans and
overlaps are resolved by label priority (rules win on structured types).
Well-known organisations are added from a dictionary unless --no-lexicon is given.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from trpii.pipeline import build_detector


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    model_path = None
    if "--model" in args:
        i = args.index("--model")
        model_path = args[i + 1]
        del args[i : i + 2]
    lexicon = "--no-lexicon" not in args
    args = [a for a in args if a != "--no-lexicon"]
    if len(args) != 2:
        print(__doc__)
        return 2
    detector = build_detector(model_path, lexicon=lexicon)
    lines = Path(args[0]).read_text(encoding="utf-8").splitlines()
    out = []
    for line in lines:
        if not line.strip():
            continue
        rec = json.loads(line)
        spans = [
            {"start": s.start, "end": s.end, "label": s.label, "attrs": {}, "score": s.score}
            for s in detector(rec["text"])
        ]
        out.append(
            json.dumps({"id": rec["id"], "text": rec["text"], "spans": spans}, ensure_ascii=False)
        )
    Path(args[1]).write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{len(out)} kayıt için tahmin yazıldı: {args[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
