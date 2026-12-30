"""Run the first Python example of both READMEs with the real model and compare what it prints.

python scripts/check_readme.py --model models/berturk-v5-s42-int8
"""

from __future__ import annotations

import argparse
import contextlib
import io
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    model = ap.parse_args().model
    wrong = 0
    for name in ("README.md", "README.tr.md"):
        code = re.search(r"```python\n(.*?)```", (ROOT / name).read_text("utf-8"), re.S)[1]
        # the comment right under a print() is what it must print
        expected = re.findall(r"\)\n# (.*)$", code, re.M)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            # a function, because a "\\" of a Windows path would mean something in a pattern
            exec(re.sub(r'Session\(".*?"\)', lambda _: f"Session({model!r})", code), {})
        printed = out.getvalue().splitlines()
        wrong += printed != expected
        print(f"{name}: {'doğru' if printed == expected else 'FARKLI'}")
        if printed != expected:
            print("  beklenen:", *expected, "  çıkan:", *printed, sep="\n  ")
    return min(wrong, 1)


if __name__ == "__main__":
    sys.exit(main())
