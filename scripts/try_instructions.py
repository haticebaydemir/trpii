"""Does the LLM greet the right person, with other instructions or other numbers?

    python scripts/try_instructions.py --model models/berturk-v5-s42-int8

Only on data/letters.jsonl; data/letters_check.jsonl is for the way that is chosen in the end.
Answers are kept in data/pred_instructions.jsonl, so a stopped run goes on where it was.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

from trpii.eval import answers
from trpii.eval.speech import read_jsonl
from trpii.pipeline import build_detector
from trpii.protect import Session

LINE = """
- Numaralar yalnızca metindeki sırayı gösterir. Birinci kişi, mesajı yazan kişi demek değildir.
- Mesajı yazan, kendini "ben ..." ya da "adım ..." diye tanıtan ya da en sona adını yazan kişidir. \
Kimin yazdığı belli değilse adla hitap etme."""


def other_examples(text: str) -> str:
    """The examples name KISI_1 again and again, which may draw a small model to it."""
    return text.replace("KISI_1", "KISI_7").replace("KURUM_1", "KURUM_4")


def ways(name: str, number: dict[str, str]) -> tuple[str, dict[str, str]]:
    """(instructions, numbers to change in the masked text)"""
    base = Session.instructions()
    if name == "bugünkü":
        return base, {}
    if name == "kural":
        return base + LINE, {}
    if name == "kural + örnek":
        return other_examples(base) + LINE, {}
    return other_examples(base) + LINE, number


WAYS = ["bugünkü", "kural", "kural + örnek", "kural + karışık numara"]


def renumber(text: str, number: dict[str, str]) -> str:
    return re.sub(r"(KISI\\?_)(\d+)", lambda m: m[1] + number.get(m[2], m[2]), text)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--llm", default="gemma3:4b")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--letters", type=Path, default=Path("data/letters.jsonl"))
    ap.add_argument("--answers", type=Path, default=Path("data/pred_instructions.jsonl"))
    a = ap.parse_args()
    llm, detector = answers.ask_ollama(a.url, a.llm), build_detector(a.model)
    items = read_jsonl(a.letters)
    done = {}
    for path in (Path("data/pred_answers.jsonl"), a.answers):  # the first is of eval.answers
        if path.exists():
            done |= {json.dumps(r["asked"]): r["raw"] for r in read_jsonl(path) if "asked" in r}
    lines = ["| yol | yazana hitap ↑ | yanlış kişiye ↓ | adla hitap yok |", "|---|---|---|---|"]
    for name in WAYS:
        greeted = []
        for item in items:
            session = Session(detector=detector)
            masked = session.mask(item["text"])
            drawn = random.Random(item["id"]).sample(range(10, 100), 9)
            number = {str(i): str(n) for i, n in enumerate(drawn, 1)}
            system, number = ways(name, number)
            asked = answers.messages("cevap", renumber(masked, number), system)
            raw = done.get(json.dumps(asked))
            if raw is None:
                raw = llm(asked)
                record = {"way": name, "id": item["id"], "asked": asked, "raw": raw}
                with a.answers.open("a", encoding="utf-8", newline="\n") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
            answer = session.restore(renumber(raw, {n: i for i, n in number.items()}))
            greeted.append(answers.greeted(item, answer))
        shares = [greeted.count(who) / len(items) for who in ("yazan", "başkası", "")]
        lines.append(f"| {name} | " + " | ".join(f"{s:.3f}" for s in shares) + " |")
        print(f"{name}: bitti", flush=True)
    print("\n" + "\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
