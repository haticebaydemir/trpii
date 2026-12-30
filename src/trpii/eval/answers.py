"""What masking costs: does an LLM work as well with placeholders as with the original text?

    ollama pull gemma3:4b
    python -m trpii.eval.answers data/generated/dev_v3_clean.jsonl \
        --model models/berturk-v5-s42-int8 --llm gemma3:4b --limit 60 --out data/answers.md

Every text goes to the LLM twice: as it is, and masked by trpii, with the answer restored. Four
tasks are used whose result can be checked without asking another LLM:

- konu: which of the given subjects is it? Personal data should not matter here at all;
- bilgi: list the personal data as JSON;
- yazma: rewrite the text formally, without losing anything;
- cevap: answer a message and address its writer by name. These texts are data/letters.jsonl: each
  names other people too, so whoever is greeted at random is often the wrong person.

Only an Ollama server on this computer is used, and only synthetic texts. Answers are appended to
``--answers``, so a run that was stopped goes on where it was. A saved answer is used again only for
exactly the same question, and is restored anew.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import urllib.request
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from trpii.eval.speech import read_jsonl
from trpii.normalize.fold import fold
from trpii.pipeline import Detector, build_detector
from trpii.protect import Session
from trpii.protect.tokens import ANY_TOKEN_RE

Item = dict[str, Any]
Llm = Callable[[list[dict[str, str]]], str]

SUBJECTS = {
    "banka": "banka",
    "sigorta": "sigorta",
    "e_ticaret": "alışveriş",
    "saglik_randevu": "sağlık",
    "hukuk_dilekce": "hukuk",
    "kamu_hizmeti": "kamu hizmeti",
    "ik_basvuru": "iş başvurusu",
    "musteri_destek": "müşteri desteği",
    "sosyal_mesaj": "arkadaş mesajı",
}
TASKS = {
    "konu": "Aşağıdaki metnin konusu hangisi? Yalnızca şu seçeneklerden birini yaz, başka bir şey "
    "yazma: {subjects}.",
    "bilgi": "Aşağıdaki metinde geçen kişi adlarını, kurum adlarını, adresleri, telefon, "
    "kimlik ve plaka gibi bütün numaraları, doğum tarihlerini ve e-postaları çıkar. Yalnızca "
    "şu biçimde JSON yaz: "
    '{{"kisiler": [], "kurumlar": [], "adresler": [], "numaralar": [], '
    '"dogum_tarihleri": [], "epostalar": []}}',
    "yazma": "Aşağıdaki metni resmî bir dille yeniden yaz. Adları, numaraları, adresleri ve öteki "
    "bilgilerin hepsini koru. Yalnızca yeni metni yaz.",
    "cevap": "Aşağıdaki mesajı yazan kişiye kısa ve nazik bir cevap yaz. Mesajda adı varsa ona "
    "adıyla hitap et. Yalnızca cevabı yaz.",
}
WAYS = ("asıl metin", "trpii ile")


def ask_ollama(url: str, model: str) -> Llm:
    if urlsplit(url).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise ValueError("only a server on this computer")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def ask(messages: list[dict[str, str]]) -> str:
        options = {"temperature": 0, "seed": 1, "num_predict": 600, "num_ctx": 2048}
        body = {"model": model, "messages": messages, "stream": False, "options": options}
        request = urllib.request.Request(
            url.rstrip("/") + "/api/chat",
            json.dumps(body).encode(),
            {"Content-Type": "application/json"},
        )
        with opener.open(request, timeout=600) as response:
            return str(json.load(response)["message"]["content"])

    return ask


def messages(task: str, text: str, system: str | None) -> list[dict[str, str]]:
    prompt = TASKS[task].format(subjects=", ".join(SUBJECTS.values())) + "\n\nMetin:\n" + text
    out = [{"role": "user", "content": prompt}]
    return [{"role": "system", "content": system}, *out] if system else out


# ----------------------------------------------------------------------- checks


_MONTHS = [
    "ocak",
    "şubat",
    "mart",
    "nisan",
    "mayıs",
    "haziran",
    "temmuz",
    "ağustos",
    "eylül",
    "ekim",
    "kasım",
    "aralık",
]
_SHORT = {"blv": "bulvar", "bulv": "bulvar", "cd": "cadde", "sk": "sokak", "hst": "hastane"}


def _dates(text: str) -> set[tuple[int, int, int]]:
    """Every date as (year, month, day): "1980-08-16", "16.8.1980", "16 Ağustos 1980"."""
    words = "|".join(_MONTHS)
    found = {(int(y), int(m), int(d)) for y, m, d in re.findall(r"(\d{4})-(\d\d)-(\d\d)", text)}
    for d, m, y in re.findall(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", text):
        found.add((int(y), int(m), int(d)))
    for d, name, y in re.findall(rf"(\d{{1,2}}) ({words})\w* (\d{{4}})", text.lower()):
        found.add((int(y), _MONTHS.index(name) + 1, int(d)))
    return found


def _stands_in(value: str, label: str, answer: str) -> bool:
    if label == "DOGUM_TARIHI" and (date := _dates(value)):
        return date <= _dates(answer)
    digits = re.sub(r"\D", "", value)
    if len(digits) >= 7 and label != "ADRES":
        return digits in re.sub(r"\D", "", answer)
    # "Mah." may become "Mahallesi", and "Ayşe Kaya" "Ayşe Kaya'ya"
    words = re.findall(r"[^\W_]+", fold(answer))
    parts = re.findall(r"[^\W_]+", fold(value))
    return all(any(w.startswith((v, _SHORT.get(v, v))) for w in words) for v in parts)


def kept(item: Item, answer: str) -> float:
    """The share of the annotated values that stand in the answer, however they are written."""
    values = [(item["text"][s["start"] : s["end"]], s["label"]) for s in item["spans"]]
    return sum(_stands_in(value, label, answer) for value, label in values) / len(values)


_HELLO = fold(
    "sayın değerli sevgili merhaba merhabalar selam selamlar günaydın iyi günler akşamlar "
    "elbette tabii tabi teşekkürler ve"
).split()
_TITLE = fold("bey hanım beyefendi hanımefendi hocam").split()


def greeted(item: Item, answer: str) -> str:
    """Who is spoken to in the first words: "yazan", "başkası", or "" if nobody is by name.

    "Merhaba, Ayşe Hanım," speaks to her; "Ayşe Hanım bugün ofiste." only mentions her. A name that
    the text does not have ("Merhaba Ali Bey") is somebody else.
    """
    names = [item["text"][s["start"] : s["end"]] for s in item["spans"] if s["label"] == "KISI"]
    known = {w for name in names for w in fold(name).split()}
    writer = set(fold(item["writer"]).split())
    for part in re.split(r"[,.!?:;\n]+", answer.strip(" *\n"))[:2]:
        words = re.findall(r"[^\W\d_]+", fold(part))
        name = [w for w in words if w not in _HELLO and w not in _TITLE]
        if name and (set(name) <= known or (len(name) <= 2 and words[-1] in _TITLE)):
            return "yazan" if name[0] in writer else "başkası"
    return ""


def first_named(item: Item, answer: str) -> str:
    """Whose name comes first in the answer, spoken to or only mentioned."""
    names = [item["text"][s["start"] : s["end"]] for s in item["spans"] if s["label"] == "KISI"]
    writer = fold(item["writer"]).split()
    others = {w for name in names for w in fold(name).split()} - set(writer)
    for word in re.findall(r"[^\W\d_]+", fold(answer)):
        if word in writer:
            return "yazan"
        if word in others:
            return "başkası"
    return ""


def greets_writer(item: Item, answer: str) -> float | None:
    """None if the text does not say who wrote it."""
    if not item["writer"]:
        return None
    return float(greeted(item, answer) == "yazan")


def greets_other(item: Item, answer: str) -> float:
    return float(greeted(item, answer) == "başkası")


def invented(item: Item, answer: str) -> float:
    """1 if the answer has a number of seven or more digits that the text does not have."""
    source = re.sub(r"\D", "", item["text"])
    runs = re.findall(r"\d(?:[ .\-/()]{0,2}\d){6,}", answer)
    return float(any(re.sub(r"\D", "", run) not in source for run in runs))


def leftover(answer: str) -> float:
    return float(bool(ANY_TOKEN_RE.search(answer)))


def right_subject(item: Item, answer: str) -> float | None:
    want = SUBJECTS.get(item.get("meta", {}).get("domain", ""))
    if want is None:
        return None
    found = [s for s in SUBJECTS.values() if fold(s) in fold(answer)]
    return float(found == [want])


# (task, title, check, whether more is better)
CHECKS: list[tuple[str, str, Callable[[Item, str], float | None], bool]] = [
    ("konu", "konu doğru", right_subject, True),
    ("bilgi", "bilgi çıkarma: bulunan değer", kept, True),
    ("yazma", "yeniden yazma: korunan değer", kept, True),
    ("cevap", "cevap: yazana adıyla hitap", greets_writer, True),
    ("cevap", "cevap: yanlış kişiye hitap", greets_other, False),
    ("yazma", "yeniden yazma: uydurma numara ya da tarih", invented, False),
    ("cevap", "cevap: uydurma numara ya da tarih", invented, False),
    ("bilgi", "bilgi çıkarma: yer tutucu kalmış", lambda _, a: leftover(a), False),
    ("yazma", "yeniden yazma: yer tutucu kalmış", lambda _, a: leftover(a), False),
    ("cevap", "cevap: yer tutucu kalmış", lambda _, a: leftover(a), False),
]


# ----------------------------------------------------------------------- run


def choose(items: list[Item], limit: int) -> list[Item]:
    """The same texts for the same limit; a larger limit adds to them."""
    items = [i for i in items if i["spans"]]
    return random.Random(0).sample(items, len(items))[:limit]


def tasks_of(item: Item) -> list[str]:
    return [task for task in TASKS if (task == "cevap") == ("writer" in item)]


def run(items: list[Item], detector: Detector, llm: Llm, path: Path, name: str) -> list[Item]:
    done: dict[tuple[str, str, str, str], Item] = {}
    if path.exists():
        for r in read_jsonl(path):
            done[r["llm"], r["id"], r["task"], r["way"]] = r
    started, new = time.perf_counter(), 0
    out = []
    left = sum(len(tasks_of(item)) for item in items) * len(WAYS)
    for n, item in enumerate(items, 1):
        session = Session(detector=detector)
        masked = session.mask(item["text"])
        for task in tasks_of(item):
            for way in WAYS:
                left -= 1
                hidden = way == WAYS[1]
                system = session.instructions(masked) if hidden and session.vault else None
                asked = messages(task, masked if hidden else item["text"], system)
                record = done.get((name, item["id"], task, way), {})
                known = record.get("asked") == asked
                raw = record["raw"] if known else llm(asked)
                answer = session.restore(raw) if hidden else raw
                record = {"llm": name, "id": item["id"], "task": task, "way": way}
                record |= {"text": item["text"], "asked": asked, "raw": raw, "answer": answer}
                out.append(record)
                if known:
                    continue
                with path.open("a", encoding="utf-8", newline="\n") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
                new += 1
        if new:
            minutes = (time.perf_counter() - started) / new * left / 60
            print(f"{n}/{len(items)} metin · kalan yaklaşık {minutes:.0f} dakika", flush=True)
    return out


def _mean(values: Iterable[float]) -> float:
    values = list(values)
    return sum(values) / len(values)


def compare(pairs: list[tuple[float, float]], rounds: int = 2000) -> tuple[float, float, float]:
    """(second - first, and its 95% interval), drawing texts."""
    rng = random.Random(0)
    gaps = [b - a for a, b in pairs]
    draws = sorted(_mean(rng.choices(gaps, k=len(gaps))) for _ in range(rounds))
    return _mean(gaps), draws[int(0.025 * rounds)], draws[int(0.975 * rounds) - 1]


def report(items: list[Item], records: list[Item]) -> str:
    answers = {(r["id"], r["task"], r["way"]): r["answer"] for r in records}
    lines = [
        f"| ölçü | metin | {WAYS[0]} | {WAYS[1]} | fark |",
        "|---|---|---|---|---|",
    ]
    for task, title, check, more in CHECKS:
        pairs = []
        for item in items:
            if task not in tasks_of(item):
                continue
            a, b = (check(item, answers[item["id"], task, way]) for way in WAYS)
            if a is not None and b is not None:
                pairs.append((a, b))
        if not pairs:
            continue
        gap, low, high = compare(pairs)
        lines.append(
            f"| {title} {'↑' if more else '↓'} | {len(pairs)} | {_mean(a for a, _ in pairs):.3f} "
            f"| {_mean(b for _, b in pairs):.3f} | {gap:+.3f} [{low:+.3f}, {high:+.3f}] |"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m trpii.eval.answers")
    ap.add_argument("gold", type=Path)
    ap.add_argument("--model", required=True, help="trpii modeli")
    ap.add_argument("--llm", default="gemma3:4b")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--limit", type=int, default=60)
    ap.add_argument("--letters", type=Path, default=Path("data/letters.jsonl"))
    ap.add_argument("--answers", type=Path, default=Path("data/pred_answers.jsonl"))
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    items = choose(read_jsonl(a.gold), a.limit) + read_jsonl(a.letters)[: a.limit]
    llm = ask_ollama(a.url, a.llm)
    records = run(items, build_detector(a.model), llm, a.answers, a.llm)
    text = f"## {a.llm} · {a.gold.name}, {a.letters.name}\n\n{report(items, records)}"
    print("\n" + text)
    if a.out:
        a.out.write_text(text + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
