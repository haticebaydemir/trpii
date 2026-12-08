"""Synthetic data generation: LLM writes templates with placeholders, code fills them.

Labels never come from the LLM. The LLM writes text such as

    "Merhaba, ben {KISI_1}. TC kimlik numaram {TCKN_1}, {KISI_1.ad} Hanım'a ulaşamadım."

and `fill()` replaces every placeholder with a fake-but-valid value, records the exact
span, and re-inflects Turkish case suffixes. Output records still need human review
(the LLM may write real-looking PII without a placeholder); they are marked so.

Backends:
  claude-cli  — Claude Code CLI in non-interactive mode (`claude -p`)
  openai      — any OpenAI-compatible endpoint (vLLM, Ollama, API), env: LLM_BASE_URL,
                LLM_API_KEY, LLM_MODEL
Only use personal accounts and hardware for this project: never an employer's.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import shutil
import subprocess
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from trpii.dataset import fake
from trpii.dataset.harmony import harmonize
from trpii.dataset.names import FEMALE_HITAP, FEMALE_PRE, MALE_HITAP, MALE_PRE

PROMPT_VERSION = "gen-v2"

DOMAINS = {
    "musteri_destek": "bir şirketin müşteri hizmetlerine yazılan destek mesajı",
    "e_ticaret": "e-ticaret sitesine iade, kargo veya sipariş şikâyeti",
    "banka": "bankaya yazılan para transferi, kart veya hesap talebi",
    "saglik_randevu": "hastane veya klinikten randevu alma ya da iptal mesajı",
    "hukuk_dilekce": "avukata veya mahkemeye yazılan dilekçe ya da bilgi notu",
    "ik_basvuru": "insan kaynaklarına iş başvurusu veya özlük bilgisi güncellemesi",
    "kargo": "kargo firmasına teslimat adresi veya gönderi sorunu",
    "sigorta": "sigorta şirketine kaza, hasar veya poliçe bildirimi",
    "kamu_hizmeti": "belediye, vergi dairesi veya SGK'ya yazılan başvuru",
    "sosyal_mesaj": "arkadaşlar veya iş arkadaşları arasında WhatsApp tarzı mesaj",
}
STYLES = {
    "resmi": "resmi ve düzgün yazılmış",
    "gunluk": "günlük konuşma dilinde, samimi",
    "kucuk_harf": "tamamen küçük harfle, noktalama az",
    "ascii": "Türkçe karakter kullanmadan (ç yerine c, ş yerine s, ı yerine i)",
    "hatali": "aceleyle yazılmış, birkaç yazım hatası içeren",
    "kisa": "çok kısa, tek veya iki cümlelik",
}
TRAPS = [
    "sipariş, kargo takip veya fatura numarası",
    "fiyat veya para tutarı",
    "saat veya tarih (doğum tarihi olmayan)",
    "yazılım sürüm numarası",
    "tek başına cadde, sokak veya meydan adı",
    "kişi adı içeren yer adı (dağ, köprü, park, okul, hastane adı)",
    "tek başına il veya ilçe adı",
    "ürün kodu, model numarası veya seri numarası",
    "kişi adı içeren marka veya şirket adı",
    "tarihi kişi, sanatçı veya sporcu adı",
    "ad olarak da kullanılan sıradan kelimeler (umut, deniz, barış, gül) cümle içinde normal anlamıyla",
    "11 haneli ama kimlik numarası olmayan bir sayı (ör. abone numarası)",
]
PLACEHOLDER_TYPES = ["KISI", "TCKN", "VKN", "IBAN", "TELEFON", "KART", "EPOSTA", "PLAKA",
                     "IP", "DOGUM_TARIHI", "PASAPORT", "ADRES", "KURUM"]  # fmt: skip

PROMPT = """Türkçe bir PII (kişisel veri) tespit modeli için sentetik test verisi üretiyorsun.

Görev: {n} farklı metin yaz.
- Alan: {domain}
- Üslup: {style}
- Her metin 1-5 cümle olsun, birbirine benzemesin.

KURALLAR (çok önemli):
1. Metinlerde HİÇBİR gerçek veya uydurma kişisel veriyi doğrudan yazma. Kişisel verinin geçeceği her yere
   bir YER TUTUCU koy. Yer tutucu türleri: {types}.
   Biçim: {{TÜR_n}} — n aynı metinde aynı varlık için aynı sayı. Örnek: {{KISI_1}}, {{TCKN_1}}, {{KISI_2}}.
2. Aynı kişiye tekrar değinirken aynı yer tutucuyu kullan. Sadece adı için {{KISI_1.ad}},
   sadece soyadı için {{KISI_1.soyad}} yaz. Örnek: "{{KISI_1.ad}} Bey", "Sayın {{KISI_1}}".
3. Unvan ve hitaplar (Sayın, Dr., Bey, Hanım) ve "TC:", "Tel:" gibi etiketler yer tutucunun DIŞINDA kalsın.
4. Kurum türünü belirt: {{KURUM_1.banka}}, {{KURUM_1.hastane}}, {{KURUM_1.kargo}}, {{KURUM_1.kamu}},
   {{KURUM_1.telekom}}, {{KURUM_1.sigorta}} veya {{KURUM_1.sirket}}.
   Kişi ve kurum yer tutucularına ek getirebilirsin: {{KISI_1}}'e, {{KURUM_1}}'dan. Sayı içeren yer tutuculara
   (TCKN, IBAN, TELEFON, KART, VKN, PLAKA, IP, PASAPORT) EK GETİRME.
5. Metinlerin yaklaşık üçte birine kişisel veri OLMAYAN ama kişisel veriye benzeyen tuzaklar koy ve bunları
   doğrudan yaz (yer tutucu kullanma). Bu çağrıda şu tuzak türlerini kullan: {traps}.
   Tuzaklarda kendi özgün değerlerini uydur; her metinde farklı olsun.
6. Metinlerin bir kısmında hiç kişisel veri olmasın.

ÇIKTI: Sadece JSON dizisi döndür, başka hiçbir şey yazma:
[{{"text": "..."}}, {{"text": "..."}}]
"""


def build_prompt(domain: str, style: str, n: int, rng: random.Random | None = None) -> str:
    traps = (rng or random.Random()).sample(TRAPS, 3)
    return PROMPT.format(
        n=n,
        domain=DOMAINS[domain],
        style=STYLES[style],
        types=", ".join(PLACEHOLDER_TYPES),
        traps="; ".join(traps),
    )


# ------------------------------------------------------------------------- fill

# Literal span with fixed text and attributes, for hand-written templates:
#   [[TELEFON|belirsiz:0850 222 00 00]]  ->  "0850 222 00 00" labelled TELEFON, attrs {belirsiz: True}
LIT_RE = re.compile(r"\[\[([A-Z_]+)((?:\|[a-z]+)*):(.+?)\]\]")
PH_RE = re.compile(r"\{([A-Z_]+?)_(\d+)(?:\.([a-z]+))?\}('[a-zçğıöşüA-ZÇĞİÖŞÜ]+)?")


@dataclass
class Filled:
    text: str
    spans: list[dict[str, Any]] = field(default_factory=list)


class FillError(ValueError):
    pass


def _value(kind: str, rng: random.Random, split: str) -> Any:
    gen = {
        "TCKN": fake.tckn,
        "VKN": fake.vkn,
        "IBAN": fake.iban,
        "TELEFON": fake.phone,
        "KART": fake.card,
        "PLAKA": fake.plate,
        "IP": fake.ip,
        "DOGUM_TARIHI": fake.birth_date,
        "PASAPORT": fake.passport,
    }
    if kind == "KISI":
        return fake.person_parts(rng, split)
    if kind == "ADRES":
        return fake.address(rng).text
    if kind == "EPOSTA":
        return fake.email(rng)
    if kind not in gen:
        raise FillError(f"unknown placeholder type {kind}")
    return gen[kind](rng)


_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜâÂîÎûÛ", "cgiosuCGIOSUaAiIuU")
_TR_LOWER = str.maketrans("Iİ", "ıi")


def styled(value: str, style: str | None) -> str:
    """Make a fake value match the text's style (lower case, no Turkish characters)."""
    if style == "ascii":
        return value.translate(_ASCII)
    if style == "kucuk_harf":
        return value.translate(_TR_LOWER).lower()
    return value


_MALE_A = tuple(h.translate(_ASCII) for h in MALE_HITAP)
_FEMALE_A = tuple(h.translate(_ASCII) for h in FEMALE_HITAP)


def _genders(template: str) -> dict[str, str]:
    """Infer KISI gender from the hitap word that follows it (Bey / Hanım ...)."""
    out: dict[str, str] = {}
    for m in re.finditer(
        r"\{KISI_(\d+)(?:\.(?:ad|soyad))?\}(?:'[^\s]+)?\s+([^\s,.!?;:]+)", template
    ):
        w = m.group(2).translate(_TR_LOWER).lower().translate(_ASCII)
        if w.startswith(_MALE_A):
            out.setdefault(m.group(1), "m")
        elif w.startswith(_FEMALE_A):
            out.setdefault(m.group(1), "f")
    for m in re.finditer(r"([^\s,.!?;:]+)\s+\{KISI_(\d+)(?:\.(?:ad|soyad))?\}", template):
        w = m.group(1).translate(_TR_LOWER).lower()
        if w in MALE_PRE:
            out.setdefault(m.group(2), "m")
        elif w in FEMALE_PRE:
            out.setdefault(m.group(2), "f")
    return out


def fill(
    template: str, rng: random.Random, split: str = "train", style: str | None = None
) -> Filled:
    values: dict[tuple[str, str], Any] = {}
    genders = _genders(template)
    # people first, so an e-mail can be derived from a person in the same text
    for m in PH_RE.finditer(template):
        if m.group(1) == "KISI" and ("KISI", m.group(2)) not in values:
            values[("KISI", m.group(2))] = fake.person_parts(rng, split, genders.get(m.group(2)))
    people = [v for (k, _), v in values.items() if k == "KISI"]
    out: list[str] = []
    spans: list[dict[str, Any]] = []
    pos = 0
    cursor = 0
    for m in PH_RE.finditer(template):
        kind, idx, part, suffix = m.group(1), m.group(2), m.group(3), m.group(4)
        chunk = template[cursor : m.start()]
        out.append(chunk)
        pos += len(chunk)
        key = (kind, idx)
        if key not in values and kind != "KURUM":
            if kind == "EPOSTA" and people and rng.random() < 0.7:
                values[key] = fake.email(rng, " ".join(rng.choice(people)))
            else:
                values[key] = _value(kind, rng, split)
        if key not in values and kind == "KURUM":
            if part is not None and part not in fake.ORG_KINDS:
                raise FillError(f"unknown KURUM kind {part}")
            values[key] = fake.organization(rng, part)
        v = values[key]
        if kind == "KISI":
            if part not in (None, "ad", "soyad"):
                raise FillError(f".{part} not allowed on KISI")
            first, last = v
            surface = first if part == "ad" else last if part == "soyad" else f"{first} {last}"
        else:
            if part and kind != "KURUM":
                raise FillError(f".{part} not allowed on {kind}")
            surface = v
        surface = styled(surface, style) if kind != "EPOSTA" else surface
        label = kind
        spans.append({"start": pos, "end": pos + len(surface), "label": label, "attrs": {}})
        out.append(surface)
        pos += len(surface)
        if suffix:
            fixed = styled(harmonize(surface, suffix), style)
            out.append(fixed)
            pos += len(fixed)
        cursor = m.end()
    out.append(template[cursor:])
    text = "".join(out)
    text, spans = _apply_literals(text, spans)
    if re.search(r"\{[A-Z_]+(_\d+)?(\.\w+)?\}", text):
        raise FillError(f"unresolved placeholder in: {text[:80]}")
    for s in spans:
        if text[s["start"] : s["end"]] != text[s["start"] : s["end"]].strip():
            raise FillError("span with surrounding whitespace")
    return Filled(text=text, spans=spans)


def _apply_literals(text: str, spans: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Resolve [[LABEL|attr:text]] markers after placeholder filling, shifting earlier spans."""
    while m := LIT_RE.search(text):
        label, attrs_s, literal = m.group(1), m.group(2), m.group(3)
        delta = len(literal) - (m.end() - m.start())
        for s in spans:
            if s["start"] >= m.end():
                s["start"] += delta
                s["end"] += delta
        attrs = {a: True for a in attrs_s.split("|") if a}
        spans.append(
            {"start": m.start(), "end": m.start() + len(literal), "label": label, "attrs": attrs}
        )
        text = text[: m.start()] + literal + text[m.end() :]
    spans.sort(key=lambda s: s["start"])
    return text, spans


# ---------------------------------------------------------------------- backends


def _extract_json_array(raw: str) -> list[dict[str, Any]]:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
    start, end = raw.find("["), raw.rfind("]")
    if start < 0 or end < 0:
        raise ValueError("no JSON array in model output")
    data = json.loads(raw[start : end + 1])
    if not isinstance(data, list):
        raise ValueError("model output is not a list")
    return [d for d in data if isinstance(d, dict) and isinstance(d.get("text"), str)]


def call_claude_cli(prompt: str, timeout: int = 300) -> str:
    """Claude Code CLI, non-interactive. Uses whatever account the CLI is logged into:
    check with `/status` inside `claude` that it is your PERSONAL account."""
    exe = shutil.which("claude")
    if exe is None:
        raise RuntimeError("`claude` bulunamadı. Claude Code CLI kurulu ve PATH'te mi?")
    proc = subprocess.run(
        [exe, "-p", "Talimatları uygula. Sadece JSON dizisi döndür.", "--output-format", "json"],
        input=prompt,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=timeout,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"claude çıkış kodu {proc.returncode}: {proc.stderr[:500]}")
    try:
        return str(json.loads(proc.stdout)["result"])
    except (json.JSONDecodeError, KeyError):
        return proc.stdout


def call_openai(prompt: str, timeout: int = 300) -> str:
    base = os.environ.get("LLM_BASE_URL", "http://localhost:8000/v1").rstrip("/")
    body = {
        "model": os.environ.get("LLM_MODEL", "default"),
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.9,
    }
    req = urllib.request.Request(
        f"{base}/chat/completions",
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {os.environ.get('LLM_API_KEY', 'none')}",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return str(json.loads(r.read())["choices"][0]["message"]["content"])


BACKENDS = {"claude-cli": call_claude_cli, "openai": call_openai}


# ------------------------------------------------------------------------ main


def run(
    backend: str, calls: int, per_call: int, split: str, seed: int, out: Path, start_id: int = 0
) -> tuple[int, int]:
    rng = random.Random(seed)
    call = BACKENDS[backend]
    written = failed = 0
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as f:
        for c in range(calls):
            domain = rng.choice(sorted(DOMAINS))
            style = rng.choice(sorted(STYLES))
            prompt = build_prompt(domain, style, per_call, rng)
            try:
                items = _extract_json_array(call(prompt))
            except Exception as e:
                print(f"[{c + 1}/{calls}] çağrı başarısız: {e}", file=sys.stderr)
                failed += per_call
                continue
            for item in items:
                try:
                    filled = fill(item["text"], rng, split, style)
                except FillError as e:
                    print(f"  atlandı: {e}", file=sys.stderr)
                    failed += 1
                    continue
                rec = {
                    "id": f"{split}-{start_id + written:06d}",
                    "text": filled.text,
                    "spans": filled.spans,
                    "meta": {
                        "split": split,
                        "subset": "gercekci",
                        "domain": domain,
                        "style": style,
                        "source": f"{backend}+{PROMPT_VERSION}",
                        "template": item["text"],
                        "needs_review": True,
                        "guideline_version": "1.0",
                    },
                }
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                written += 1
            print(f"[{c + 1}/{calls}] {domain}/{style}: {len(items)} metin")
    return written, failed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="trpii sentetik veri üretimi")
    ap.add_argument("--backend", choices=sorted(BACKENDS), required=True)
    ap.add_argument("--calls", type=int, default=1, help="LLM çağrı sayısı")
    ap.add_argument("--per-call", type=int, default=10, help="çağrı başına metin")
    ap.add_argument("--split", choices=["train", "dev", "test"], default="test")
    ap.add_argument("--seed", type=int, default=None, help="boş bırakılırsa benzersiz seed seçilir")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    start = sum(1 for _ in a.out.open(encoding="utf-8")) if a.out.exists() else 0
    seed = a.seed if a.seed is not None else random.SystemRandom().randrange(2**31)
    print(f"seed: {seed}")
    written, failed = run(a.backend, a.calls, a.per_call, a.split, seed, a.out, start)
    print(f"{written} örnek yazıldı ({a.out}), {failed} başarısız")
    return 0 if written else 1


if __name__ == "__main__":
    sys.exit(main())
