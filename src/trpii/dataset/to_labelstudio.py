"""JSONL -> Label Studio import file with pre-annotations.

kullanım: python -m trpii.dataset.to_labelstudio <girdi.jsonl> <cikti.json>
"""

import json
import sys
from pathlib import Path

from trpii.dataset.labelstudio import to_tasks


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    recs = [json.loads(line) for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()]
    Path(sys.argv[2]).write_text(
        json.dumps(to_tasks(recs), ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(f"{len(recs)} görev yazıldı: {sys.argv[2]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
