"""Filter LLM-generated records and re-fill their templates with new fake values.

Filtering drops records whose *template* already contains PII written literally
(the LLM ignored the placeholder rule), because such PII would be in the text
without a label. Every kept template is then filled 1 + N times from the current
pools (the original fill is not reused): no LLM call, exact labels.

    python -m trpii.dataset.clean data/generated/train_raw*.jsonl \\
        --out data/generated/train_clean.jsonl --refill 4 --noise 0.45 \\
        --exclude data/reviewed/test_all.jsonl data/generated/dev_v3_clean.jsonl
"""

from __future__ import annotations

import argparse
import itertools
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from trpii.dataset import fake, names
from trpii.dataset.generate import LIT_RE, PH_RE, FillError, fill
from trpii.dataset.noise import add_noise
from trpii.detect import detect

_FIRST = set(names.MALE) | set(names.FEMALE)
_LAST = set(names.SURNAMES)
_HITAP = ("Bey", "Hanım", "Hoca", "Abla", "Abi", "Ağabey")
_TOKEN = re.compile(r"[A-ZÇĞİÖŞÜ][a-zçğıöşü]+")

# A person placeholder directly followed by a place word is a place name, not a person.
_PLACE_AFTER_KISI = re.compile(
    r"(?:\{KISI[^{}]*\}|\[\[KISI[^\]]*\]\])\s*['’]?\s*(?:cad\.|caddesi|cadde|sokak|sokağı|sk\.|bulvarı|blv\.|köprüsü|"
    r"meydanı|parkı|dağı|camii|havalimanı|stadyumu|kültür merkezi)",
    re.IGNORECASE,
)

# Organisations the LLM tends to write literally. Guideline v1.2: a single named
# institution (national ones included) is KURUM, so a literal mention would be unlabeled.
_EXTRA_ORGS = (
    "Yargıtay",
    "Danıştay",
    "Sayıştay",
    "SGK",
    "e-Devlet",
    "UYAP",
    "MHRS",
    "e-Nabız",
    "İŞKUR",
    "PTT",
    "TÜİK",
    "ÖSYM",
    "e-Okul",
    "Turkcell",
    "Vodafone",
    "Türk Telekom",
    "Akbank",
    "Halkbank",
    "VakıfBank",
    "Yapı Kredi",
    # not here: words that are also ordinary Turkish (YÖK=yok, Garanti, Ziraat, GİB~gib)
)
# Organisations whose name is also an ordinary word.
_WORDS = {
    "getir",
    "gratis",
    "koton",
    "file market",
    "guven hastanesi",
    "koru hastanesi",
    "metro market",
}
# Known people whom the templates mention without a placeholder: they would be unlabelled.
_KNOWN_PEOPLE = re.compile(
    r"(?:Barış Manço|Baris Manco|Orhan Pamuk|Aziz Sancar|Sabahattin Ali|Cemal Süreya)"
    r"(?!\w|(?:['’]\w+)? (?:Cad|Sok|Bulvar|Park|Meydan|Köprü|Kültür|Lise|Orta|İlk|Okul))"
)
_KNOWN_ORGS = sorted(
    {n for pool in fake.ORG_BY_KIND.values() for n in pool if fake._org_key(n) not in _WORDS}
    | set(fake._TEST_ORGS)
    | set(_EXTRA_ORGS),
    key=len,
    reverse=True,
)
_ORG_BY_KEY = {fake._org_key(n): n for n in _KNOWN_ORGS}
_ORG_RE = re.compile(
    r"(?<!\w)(?:"
    + "|".join(re.escape(k) for k in sorted(_ORG_BY_KEY, key=len, reverse=True))
    + r")(?!\w)"
)


def _merge_adjacent_kisi(text: str, spans: list[Any]) -> list[Any]:
    """Guideline 3.4: name parts separated only by spaces form ONE KISI span."""
    if not all(isinstance(s, dict) for s in spans):
        return spans
    out: list[dict[str, Any]] = []
    for s in sorted(spans, key=lambda s: s["start"]):
        prev = out[-1] if out else None
        if (
            prev is not None
            and prev["label"] == "KISI" == s["label"]
            and s["start"] > prev["end"]
            and text[prev["end"] : s["start"]].strip(" ") == ""
        ):
            out[-1] = {**prev, "end": s["end"]}
        else:
            out.append(s)
    return out


def _strip_placeholders(template: str) -> str:
    t = LIT_RE.sub(" X ", template)
    return PH_RE.sub(" X ", t)


def problems(template: str) -> list[str]:
    """Reasons a template is unusable; empty list means keep."""
    out: list[str] = []
    bare = _strip_placeholders(template)
    for sp in detect(bare):
        out.append(f"literal {sp.label}: {bare[sp.start : sp.end]!r}")
    toks = [(m.group(), m.end()) for m in _TOKEN.finditer(bare)]
    for (a, _), (b, _) in itertools.pairwise(toks):
        if a in _FIRST and (b in _LAST or b in _HITAP):
            out.append(f"literal name: {a} {b}")
    if m := _KNOWN_PEOPLE.search(bare):
        out.append(f"literal name: {m.group()}")
    if _PLACE_AFTER_KISI.search(template):
        out.append("KISI placeholder inside a place name")
    bare_key = fake._org_key(bare)
    m = _ORG_RE.search(bare_key)
    if m:
        out.append(f"literal KURUM: {_ORG_BY_KEY[m.group()]}")
    if "{" in bare or "}" in bare:
        out.append("broken placeholder")
    return out


def _key(template: str) -> str:
    return re.sub(r"\s+", " ", template.strip().lower())


def _read(paths: list[Path]) -> list[dict[str, Any]]:
    lines = [line for p in paths for line in p.read_text(encoding="utf-8").split("\n")]
    return [json.loads(line) for line in lines if line.strip()]


def clean(
    records: list[dict[str, Any]],
    refill: int = 0,
    seed: int = 0,
    noise: float = 0.0,
    exclude: frozenset[str] = frozenset(),
) -> tuple[list[dict[str, Any]], Counter[str]]:
    rng = random.Random(seed)
    stats: Counter[str] = Counter()
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for r in records:
        meta = r.get("meta", {})
        tpl = meta.get("template")
        if not isinstance(tpl, str):
            stats["no_template"] += 1
            continue
        key = _key(tpl)
        if key in seen:
            stats["duplicate"] += 1
            continue
        seen.add(key)
        if key in exclude:
            stats["in_test"] += 1
            continue
        if len(tpl.strip()) < 15:
            stats["too_short"] += 1
            continue
        if problems(tpl):
            stats["literal_pii"] += 1
            continue
        stats["kept"] += 1
        split = meta.get("split", "train")
        # every copy, the first one included, is filled anew: values always come from the
        # current pools and split rules, never from the run that produced the template
        for k in range(refill + 1):
            style = meta.get("style")
            try:
                f = fill(tpl, rng, split, style)
            except FillError:
                stats["refill_error"] += 1
                continue
            rec = {
                "id": f"{r['id']}-r{k}",
                "text": f.text,
                "spans": _merge_adjacent_kisi(f.text, f.spans),
                "meta": {**meta, "refill": k},
            }
            if k and rng.random() < noise:  # the first copy stays clean
                rec = add_noise(rec, rng)
                stats["noisy"] += 1
            out.append(rec)
            stats["filled"] += 1
    return out, stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="trpii: üretilen veriyi temizle ve yeniden doldur")
    ap.add_argument("inputs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--refill", type=int, default=0, help="şablon başına EK doldurma (toplam 1+N)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument(
        "--exclude", nargs="*", type=Path, default=[], help="şablonları eğitime girmeyecek dosyalar"
    )
    ap.add_argument("--noise", type=float, default=0.0, help="özensiz yazılan kopyaların payı")
    ap.add_argument("--show", type=int, default=5, help="elenen örneklerden kaç tanesi gösterilsin")
    a = ap.parse_args(argv)
    records = _read(a.inputs)
    held_out = [r.get("meta", {}).get("template") for r in _read(a.exclude)]
    exclude = frozenset(_key(t) for t in held_out if isinstance(t, str))
    shown = 0
    for r in records:
        tpl = r.get("meta", {}).get("template", "")
        why = problems(tpl) if isinstance(tpl, str) else []
        if why and shown < a.show:
            print(f"ELENDİ {r['id']}: {'; '.join(why)}")
            shown += 1
    out, stats = clean(records, a.refill, a.seed, a.noise, exclude)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"girdi {len(records)} · " + " · ".join(f"{k} {v}" for k, v in sorted(stats.items())))
    print(f"çıktı {len(out)} örnek → {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
