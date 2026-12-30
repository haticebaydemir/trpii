"""Does the LLM greet the right person, with other instructions or other numbers?

    python scripts/try_instructions.py --model models/berturk-v5-s42-int8

The outcome is Session.instructions(): "örneksiz + yazanı söyle", without a line about the writer
where the text does not name one. Only on data/letters.jsonl; data/letters_check.jsonl is for the
way that is chosen in the end.
With --llm gemma3:12b --ways "asıl metin" bugünkü it shows whether only a small LLM is misled.
Answers are kept in data/pred_instructions.jsonl, so a stopped run goes on where it was.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

from trpii.eval import answers
from trpii.eval.speech import read_jsonl
from trpii.pipeline import build_detector
from trpii.protect import Session

LINE = """
- Numaralar yalnızca metindeki sırayı gösterir. Birinci kişi, mesajı yazan kişi demek değildir.
- Mesajı yazan, kendini "ben ..." ya da "adım ..." diye tanıtan ya da en sona adını yazan kişidir. \
Kimin yazdığı belli değilse adla hitap etme."""


PLAIN = answers.WAYS[0]  # the text is not masked

FIRST = """\
Metinde kişisel veriler [KISI_1], [TELEFON_1], [KURUM_2] gibi yer tutucularla değiştirildi.
- Yer tutucuları köşeli parantezleriyle, hiç değiştirmeden kullan; gerçek değeri tahmin etme.
- Aynı numara aynı kişidir: [KISI_1_AD] kişinin adı, [KISI_1_SOYAD] soyadı, [KISI_1_TAM] tam adıdır.
- Ekleri kesme işaretiyle ayır: [KISI_1]'e, [KURUM_1]'dan.
- Metinde olmayan yeni bir numara uydurma."""

# The first answers copied "[KURUM_2]" and "[TELEFON_1]" from the examples in the instructions.
NO_EXAMPLES = """\
Metindeki kişisel veriler, köşeli parantez içinde türü ve numarası yazan yer tutucularla \
değiştirildi.
- Yalnızca metinde gördüğün yer tutucuları kullan ve parantezleriyle, harfi harfine aynen yaz. \
Metinde olmayan yer tutucu yazma, gerçek değeri tahmin etme.
- Numarası aynı olan kişi yer tutucuları aynı kişidir: sonu _AD olan kişinin adı, _SOYAD olan \
soyadı, _TAM olan tam adıdır.
- Ekleri parantezden sonra kesme işaretiyle ayır.
- Metinde olmayan yeni bir numara uydurma."""

_TOKEN = r"(\[KISI_\d+(?:_[A-Z]+)?\])"
_WRITER = [
    re.compile(rf"\b(?:ben|adım|ismim)[\s:,]+{_TOKEN}", re.IGNORECASE),
    re.compile(rf"{_TOKEN}\s+ben\b", re.IGNORECASE),
    # a name after the last sentence
    re.compile(rf"(?:[.!?]|\b(?:saygılarımla|teşekkürler|sevgiler)\b,?)\s*{_TOKEN}[\s.]*\Z", re.I),
]


def writer(masked: str) -> str | None:
    """The placeholder of whoever wrote the text, if the text says so."""
    for pattern in _WRITER:
        if m := pattern.search(masked):
            return m[1]
    return None


def other_examples(text: str) -> str:
    """The examples name KISI_1 again and again, which may draw a small model to it."""
    return text.replace("KISI_1", "KISI_7").replace("KURUM_1", "KURUM_4")


def ways(name: str, masked: str, number: dict[str, str]) -> tuple[str, dict[str, str]]:
    """(instructions, numbers to change in the masked text)"""
    base = FIRST
    if name == PLAIN:
        return "", {}
    if name == "bugünkü":
        return base, {}
    if name == "kural":
        return base + LINE, {}
    if name == "kural + örnek":
        return other_examples(base) + LINE, {}
    if name == "kural + karışık numara":
        return other_examples(base) + LINE, number
    if name == "örneksiz + kural":
        return NO_EXAMPLES + LINE, {}
    who = writer(masked)
    if name.startswith("göndereni söyle"):
        # Told "mesajı yazan kişi [KISI_2]", the LLM often signed its own answer with [KISI_2].
        known = (
            f"Metni gönderen: {who}. Cevap yazılacaksa cevap {who} için yazılır ve ona hitap "
            "edilir. Öteki kişiler yalnızca metinde anılıyor. Cevabı kimsenin adıyla imzalama."
            if who
            else "Metni kimin gönderdiği belli değil. Cevap yazılacaksa kimseye adıyla hitap etme."
        )
        number = number if "karışık" in name else {}
        return f"{NO_EXAMPLES}\n- {renumber(known, number)}", number
    known = f"Mesajı yazan kişi {who}." if who else "Mesajı kimin yazdığı belli değil."
    return f"{NO_EXAMPLES}\n- {known}", {}


WAYS = [
    PLAIN,
    "bugünkü",
    "kural",
    "kural + örnek",
    "kural + karışık numara",
    "örneksiz + kural",
    "örneksiz + yazanı söyle",
    "göndereni söyle",
    "göndereni söyle + karışık numara",
]


def renumber(text: str, number: dict[str, str]) -> str:
    return re.sub(r"(KISI\\?_)(\d+)", lambda m: m[1] + number.get(m[2], m[2]), text)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--llm", default="gemma3:4b")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--letters", type=Path, default=Path("data/letters.jsonl"))
    ap.add_argument("--answers", type=Path, default=Path("data/pred_instructions.jsonl"))
    ap.add_argument("--ways", nargs="+", default=WAYS, choices=WAYS)
    a = ap.parse_args()
    llm, detector = answers.ask_ollama(a.url, a.llm), build_detector(a.model)
    items = read_jsonl(a.letters)
    done = {}
    for path in (Path("data/pred_answers.jsonl"), a.answers):  # the first is of eval.answers
        if path.exists():
            for r in read_jsonl(path):
                if "asked" in r:
                    done[r.get("llm", "gemma3:4b"), json.dumps(r["asked"])] = r["raw"]
    head = "| yol | yazana hitap ↑ | yanlış kişiye ↓ | adla hitap yok | yer tutucu kalmış ↓ |"
    lines = [head, "|---|---|---|---|---|"]
    started, new = time.perf_counter(), 0
    for done_ways, name in enumerate(a.ways):
        greeted, left = [], 0.0
        for n, item in enumerate(items, 1):
            session = Session(detector=detector)
            masked = item["text"] if name == PLAIN else session.mask(item["text"])
            drawn = random.Random(item["id"]).sample(range(10, 100), 9)
            number = {str(i): str(n) for i, n in enumerate(drawn, 1)}
            system, number = ways(name, masked, number)
            asked = answers.messages("cevap", renumber(masked, number), system or None)
            raw = done.get((a.llm, json.dumps(asked)))
            if raw is None:
                raw = llm(asked)
                record = {"llm": a.llm, "way": name, "id": item["id"], "asked": asked, "raw": raw}
                with a.answers.open("a", encoding="utf-8", newline="\n") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
                new += 1
                if n % 5 == 0:
                    left_calls = (len(a.ways) - done_ways) * len(items) - n
                    minutes = (time.perf_counter() - started) / new * left_calls / 60
                    print(f"{name} {n}/{len(items)} · en çok {minutes:.0f} dakika", flush=True)
            answer = session.restore(renumber(raw, {n: i for i, n in number.items()}))
            greeted.append(answers.greeted(item, answer))
            left += answers.leftover(answer) / len(items)
        shares = [greeted.count(who) / len(items) for who in ("yazan", "başkası", "")]
        lines.append(f"| {name} | " + " | ".join(f"{s:.3f}" for s in [*shares, left]) + " |")
        print(f"{name}: bitti", flush=True)
    print(f"\n{a.llm}\n\n" + "\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
