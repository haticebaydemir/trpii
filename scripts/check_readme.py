"""Check with the real model that the README example and the demo picture are true.

python scripts/check_readme.py --model HaticeB/trpii
"""

from __future__ import annotations

import argparse
import contextlib
import io
import re
import sys
from pathlib import Path

from trpii import Session

ROOT = Path(__file__).parents[1]
# What docs/demo.gif shows for the text that the demo page starts with.
PICTURE = (
    "Merhaba, ben [KISI_1]. [KURUM_1] hesabıma giriş yapamıyorum. Numaram [TELEFON_1], e-postam "
    "[EPOSTA_1]. Kartı [ADRES_1] adresine gönderir misiniz?"
)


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
    page = (ROOT / "src/trpii/server/demo.html").read_text("utf-8")
    masked = Session(model).mask(re.search(r'<textarea id="text">(.*?)</textarea>', page, re.S)[1])
    wrong += masked != PICTURE
    print("docs/demo.gif:", "doğru" if masked == PICTURE else f"FARKLI\n  {masked}")
    return min(wrong, 1)


if __name__ == "__main__":
    sys.exit(main())
