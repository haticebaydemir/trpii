"""Run the trpii detector over a JSONL file (uses only each record's text).

kullanım: python -m trpii.predict <girdi.jsonl> <tahmin.jsonl>
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from trpii.detect import detect


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 2:
        print(__doc__)
        return 2
    lines = Path(args[0]).read_text(encoding="utf-8").splitlines()
    out = []
    for line in lines:
        if not line.strip():
            continue
        rec = json.loads(line)
        spans = [
            {"start": s.start, "end": s.end, "label": s.label, "attrs": {}, "score": s.score}
            for s in detect(rec["text"])
        ]
        out.append(
            json.dumps({"id": rec["id"], "text": rec["text"], "spans": spans}, ensure_ascii=False)
        )
    Path(args[1]).write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"{len(out)} kayıt için tahmin yazıldı: {args[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
