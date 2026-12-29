"""Measure trpii on data that other people made: the Turkish part of DialogPII.

DialogPII (Zenodo 20863452, CC BY 4.0) holds invented dialogs, and the same dialogs read by a
synthetic voice and transcribed with Whisper.

    python -m trpii.eval.external prepare DialogPII.zip data/external/dialogpii
    python -m trpii.eval.external score data/external/dialogpii --model models/berturk-v4

Half of the dialogs are for development. The other half is scored only with ``--final``, once,
after all changes are done; its mistakes are not written out.

Their annotation differs from ours, so spans are not compared one to one:

- An entity counts as found when every word of it is masked, whatever the label.
- Titles ("Dr. Ayşe Kaya") are not part of a name here; a title alone is skipped.
- A city, a date or a profession alone is not personal data here; masking one is no mistake.
- CODE holds any number that identifies something. trpii knows only some of these kinds, so it is
  shown in the table but left out of the total.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path, PurePosixPath
from typing import Any

from trpii.eval.speech import _words as split_words
from trpii.eval.speech import interval, judge, read_jsonl, recall
from trpii.normalize.fold import fold
from trpii.pipeline import Detector, build_detector

Item = dict[str, Any]

LABELS = {
    "PERSON": "KISI", "ORG": "KURUM", "PHONE": "TELEFON", "EMAIL": "EPOSTA",
    "STREET": "ADRES", "HOUSENUMBER": "ADRES", "ZIP": "ADRES", "CODE": "CODE",
}  # fmt: skip
NOT_IN_TOTAL = {"CODE"}
SOURCES = {"dialogs": "yazi", "transcripts": "konusma"}

_TITLES = """abi abla ağabey amca av avukat bay bayan bey beyefendi doç doçent doktor dr efendi
hakim hanım hanımefendi hâkim hemşire hoca hocam komiser memur memure müdür op öğretmen polis prof
profesör psikolog savcı sayın sn terapist teyze uzm uzman yard yrd"""
TITLES = frozenset(fold(_TITLES).split())

# --------------------------------------------------------------------- prepare


def label_of(kind: str) -> str:
    """Their label names in one spelling: "City", "LOC-STREET" -> CITY, STREET."""
    name = re.sub(r"[^A-Z]+", "_", kind.upper()).strip("_")
    return re.sub(r"^(?:LOC|LOCATION|CODE|PERSON|DATETIME)_(?=[A-Z])", "", name)


def part_of(dialog: str) -> str:
    """dev or final. The written and the spoken form of a dialog are always in the same part."""
    return "dev" if hashlib.sha1(dialog.encode()).digest()[0] % 2 else "final"


def _turkish_files(archive: zipfile.ZipFile) -> Iterator[tuple[str, str, Any]]:
    """(yazi or konusma, scenario, content) of every Turkish file."""
    for name in sorted(archive.namelist()):
        path = PurePosixPath(name)
        source = next((SOURCES[p] for p in path.parts if p in SOURCES), None)
        if source is None or path.suffix != ".json" or path.name.startswith("."):
            continue
        if "__MACOSX" in path.parts or not path.name.upper().startswith("TR_"):
            continue
        scenario = path.stem[3:].removesuffix("_transcript")
        yield source, scenario, json.loads(archive.read(name).decode("utf-8-sig"))


def prepare(source: Path, folder: Path) -> tuple[Counter[str], Counter[str], int]:
    """Write one file per source and part. Returns texts, labels, and broken annotations."""
    out: dict[str, list[Item]] = defaultdict(list)
    kinds: Counter[str] = Counter()
    broken = 0
    with zipfile.ZipFile(source) as archive:
        for form, scenario, content in _turkish_files(archive):
            for position, chat in enumerate(content["dialogs"]):
                dialog = f"{scenario}-{chat.get('chat_number', position)}"
                body = chat.get("dialog", chat)
                for i, turn in enumerate(body["turns"] if isinstance(body, dict) else body):
                    text, spans = turn["text"], []
                    for a in turn.get("annotations") or []:
                        if text[a["start"] : a["end"]] != a["text"]:
                            broken += 1
                            continue
                        label = label_of(a["type"])
                        kinds[label] += 1
                        spans.append({"start": a["start"], "end": a["end"], "label": label})
                    record = {"id": f"{dialog}-{i}", "dialog": dialog, "scenario": scenario}
                    out[f"{form}_{part_of(dialog)}"].append(record | {"text": text, "spans": spans})
    folder.mkdir(parents=True, exist_ok=True)
    for name, items in out.items():
        lines = [json.dumps(x, ensure_ascii=False) for x in items]
        (folder / f"{name}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return Counter({name: len(items) for name, items in sorted(out.items())}), kinds, broken


# ----------------------------------------------------------------------- score


def words_of(text: str, span: Item) -> list[tuple[int, int]]:
    """The words that must be masked, without suffixes after an apostrophe and without titles."""
    found = split_words(text[span["start"] : span["end"]])
    if span["label"] == "PERSON":
        while found and found[0].key in TITLES:
            del found[0]
        while found and found[-1].key in TITLES:
            del found[-1]
    return [(span["start"] + w.start, span["start"] + w.end) for w in found]


def score(items: list[Item], detector: Detector) -> dict[str, Any]:
    counts: dict[str, Counter[str]] = defaultdict(Counter)
    scenarios: dict[str, Counter[str]] = defaultdict(Counter)
    dialogs: dict[str, Counter[str]] = defaultdict(Counter)
    extra: Counter[str] = Counter()
    problems: list[str] = []
    for item in items:
        text = item["text"]
        spans = detector(text)
        masked = [False] * len(text)
        for s in spans:
            masked[s.start : s.end] = [True] * (s.end - s.start)
        for gold in item["spans"]:
            words = words_of(text, gold)
            if gold["label"] not in LABELS or not words:
                continue
            label = LABELS[gold["label"]]
            outcome = judge(words, masked)
            counts[label][outcome] += 1
            if label not in NOT_IN_TOTAL:
                scenarios[item["scenario"]][outcome] += 1
                dialogs[item["dialog"]][outcome] += 1
            if outcome != "tam":
                value = text[gold["start"] : gold["end"]]
                problems.append(f"- {outcome} {label} | {value} | {text}")
        for s in spans:
            if all(s.end <= g["start"] or g["end"] <= s.start for g in item["spans"]):
                extra[s.label] += 1
                problems.append(f"- fazladan {s.label} | {text[s.start : s.end]} | {text}")
    return {
        "counts": dict(counts), "scenarios": dict(scenarios), "dialogs": list(dialogs.values()),
        "extra": extra, "problems": problems, "n": len(items),
        "words": sum(len(x["text"].split()) for x in items),
    }  # fmt: skip


def report(title: str, res: dict[str, Any]) -> str:
    counted = [c for label, c in res["counts"].items() if label not in NOT_IN_TOTAL]
    total: Counter[str] = sum(counted, Counter())
    low, high = interval(res["dialogs"]) if res["dialogs"] else (0.0, 0.0)
    extra = res["extra"]
    rate = 1000 * extra.total() / max(1, res["words"])
    kinds = ", ".join(f"{label} {n}" for label, n in extra.most_common()) or "yok"
    out = [
        f"## {title}: {len(res['dialogs'])} diyalog, {res['n']} konuşma sırası",
        "",
        f"tam maskelenen: **{recall(total):.3f}** [{low:.3f}, {high:.3f}]",
        f"fazladan işaret: 1000 kelimede {rate:.1f} ({kinds})",
        "senaryolar: "
        + ", ".join(f"{name} {recall(c):.2f}" for name, c in sorted(res["scenarios"].items())),
        "",
        "| tür | tam maskelenen | tam | kısmi | kaçan |",
        "|---|---|---|---|---|",
    ]
    for label, c in sorted(
        res["counts"].items(), key=lambda kv: (kv[0] in NOT_IN_TOTAL, -kv[1].total())
    ):
        name = f"{label} (toplama dahil değil)" if label in NOT_IN_TOTAL else label
        out.append(f"| {name} | {recall(c):.2f} | {c['tam']} | {c['kısmi']} | {c['kaçan']} |")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m trpii.eval.external")
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare", help="Türkçe bölümü ayır, geliştirme ve final diye böl")
    p.add_argument("source", type=Path)
    p.add_argument("folder", type=Path)
    s = sub.add_parser("score")
    s.add_argument("folder", type=Path)
    s.add_argument("--model")
    s.add_argument("--final", action="store_true", help="saklanan yarı; yalnızca en sonda bir kez")
    a = ap.parse_args(argv)
    if a.command == "prepare":
        files, kinds, broken = prepare(a.source, a.folder)
        if not files:
            print(f"{a.source} içinde Türkçe dosya bulunamadı", file=sys.stderr)
            return 1
        print("\n".join(f"{name}.jsonl: {n} konuşma sırası" for name, n in files.items()))
        print("etiketler: " + ", ".join(f"{k} {n}" for k, n in kinds.most_common()))
        print(f"metniyle uyuşmayan etiket: {broken}")
        return 0

    part = "final" if a.final else "dev"
    problems: list[str] = []
    for title, name, speech in (
        ("yazılı", "yazi", False),
        ("konuşma dökümü, yazı modu", "konusma", False),
        ("konuşma dökümü, konuşma modu", "konusma", True),
    ):
        path = a.folder / f"{name}_{part}.jsonl"
        if not path.exists():
            continue
        res = score(read_jsonl(path), build_detector(a.model, speech=speech))
        print(report(f"{title} ({part})", res))
        problems += [f"\n# {title}\n", *res["problems"]]
    if not a.final:
        out = a.folder / "problems_dev.md"
        out.write_text("\n".join(problems) + "\n", encoding="utf-8")
        print(f"kaçanlar: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
