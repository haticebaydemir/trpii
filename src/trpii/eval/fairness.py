"""Are names of every origin found equally well?

    python -m trpii.eval.fairness --model models/berturk-v5-s42 --out data/fairness.md

Every name stands in the same sentences, so a difference between two groups comes from the names
and not from the text. No person in the training data has one of these names or surnames, so
nothing is remembered; names that are also words ("bahar") do occur there, but not as people. Names
found here to be hard must not be added to it either, only others of the same origin.

A group says where a name comes from, not the person who bears it: many names belong to more than
one, and the lists were made by hand. The names are combined at random and mean nobody.

A name counts as found when all its letters are masked, under any label. The interval of a
difference is made by drawing names, not texts: twenty sentences with one name are not twenty
independent observations.
"""

from __future__ import annotations

import argparse
import random
import sys
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from trpii.pipeline import THRESHOLD, Detector, build_detector
from trpii.protect.suffix import fit

# group -> (women, men)
NAMES: dict[str, tuple[str, str]] = {
    "Türkçe, yaygın": (
        "Selin Songül Burcu Gülşen Aslıhan Sibel Ceyda Ezgi Nilgün Bengü Tülay Ayça",
        "Serdar Koray Erkan Alper Orhan Tuncay Levent Oktay Gökhan Tayfun Cengiz Taylan",
    ),
    "eski kuşak": (
        "Müşerref Mürüvvet Nermin Perihan Semiha Türkan Vildan Makbule Nezihe Melahat Belkıs Lamia",
        "Hulusi Fahrettin Hilmi Niyazi Sıtkı Rıza Vehbi İhsan Nurettin Zekeriya Nizamettin Şakir",
    ),
    "Kürtçe": (
        "Evîn Hêja Avaşîn Nûda Bêrîtan Sozdar Perwîn Xezal Rewşen Mizgîn Dilşa Binevş",
        "Baran Şervan Rizgar Dilovan Serdem Agit Cegerxwîn Siyabend Jiyar Bahoz Heval Argeş",
    ),
    "Arapça kökenli": (
        "Ümmügülsüm Hafsa Safiye Halime Nesibe Cüveyriye Hacire Sare Şüheda Zeliha Afra Ümeyye",
        "Abdussamed Ebubekir Yakup Muaz Üsame Bünyamin Zeyd Cafer Abdulhak Selman Habib Ensar",
    ),
    "Arap ülkeleri": (
        "Rima Amira Noor Yasmeen Hanan Reem Dima Rasha Samar Lubna Ghada Maysa",
        "Bassam Tariq Fadi Walid Mahmoud Yaser Ziad Nizar Ayman Hussam Rami Majid",
    ),
    "Avrupa ve Kafkasya": (
        "Ekaterina Irina Sofia Emma Julia Katarzyna Ingrid Oksana Chloe Nino Hannah Lucia",
        "Dmitri Sergey Michael Andrei Lukas Pierre Oleksandr Marco Stefan William Davit Viktor",
    ),
    "sözcük olan adlar": (
        "Bahar Sevinç İnci Irmak Menekşe Nazlı Yonca Damla Defne Pelin Ceylan Gonca",
        "Uğur Devrim Ümit Doruk Utku Ozan Tan Çınar Atılgan Güven Poyraz Özgün",
    ),
}
BASE = "Türkçe, yaygın"  # the others are compared with it
_FOREIGN = {"Arap ülkeleri", "Avrupa ve Kafkasya"}  # "Irina" in small letters is "irina"
SURNAMES = ["Tosun", "Karaca", "Gencer", "Baysal", "Akman", "Tokgöz"]

# {} is the name; a suffix after it is fitted to the name
SENTENCES = [
    "Merhaba, ben {}. Dün bir başvuru yapmıştım.",
    "{} ile görüşebilir miyim?",
    "Kaydı {} adına açtık, sistemde görünüyor.",
    "Dosyayı {}'a ilettim, cevap bekliyorum.",
    "Yarınki toplantıya {} da katılacak.",
    "{} bugün izinliymiş, yarın arayın dediler.",
    "Paketi komşum {} teslim almış.",
    "Bu konuyu en iyi {} bilir.",
    "Sabah {}'ı aradım ama telefonu kapalıydı.",
    "Teşekkürler {}, çok yardımcı oldunuz.",
    "Tamam {}. Akşam haberleşiriz.",
    "Fatura {}'ın üzerine kesilmiş, düzeltilmesini istiyorum.",
    "Randevuyu {} için almıştım, saati değişebilir mi?",
    "Geçen hafta {}'dan bir mesaj geldi.",
    "Şikâyetim {} hakkında değil, uygulama hakkında.",
    "Siparişi veren {}, teslim alan ben olacağım.",
    "Eşim {} de aynı sorunu yaşadı.",
    "Başvuruyu inceleyen kişi {} olarak yazıyor.",
    "Çocuğun öğretmeni {}, numarası bende yok.",
    "Şey, {} mi demiştiniz? Tam duyamadım.",
]
FORMS = ("ad", "ad soyad", "küçük harfle ad soyad")


@dataclass(frozen=True)
class Case:
    group: str
    gender: str
    name: str
    form: str
    text: str
    start: int
    end: int


def _small(text: str, foreign: bool) -> str:
    return (text if foreign else text.replace("I", "ı")).replace("İ", "i").lower()


def cases() -> Iterator[Case]:
    for group, pools in NAMES.items():
        for gender, pool in zip(("kadın", "erkek"), pools, strict=True):
            for i, first in enumerate(pool.split()):
                for form in FORMS:
                    for j, sentence in enumerate(SENTENCES):
                        # the same surnames, equally often, in every group
                        last = "" if form == "ad" else " " + SURNAMES[(i + j) % len(SURNAMES)]
                        value = first + last
                        before, after = sentence.split("{}")
                        if after.startswith("'"):
                            suffix, _, rest = after[1:].partition(" ")
                            after = f"'{fit(suffix, value, 'KISI')} {rest}"
                        if form.startswith("küçük"):
                            foreign = group in _FOREIGN
                            value = _small(first, foreign) + _small(last, False)
                            before, after = _small(before, False), _small(after, False)
                        start = len(before)
                        text = before + value + after
                        yield Case(group, gender, first, form, text, start, start + len(value))


def found(detector: Detector, case: Case) -> bool:
    masked = [False] * len(case.text)
    for s in detector(case.text):
        masked[s.start : s.end] = [True] * (s.end - s.start)
    return all(masked[i] for i in range(case.start, case.end) if case.text[i].isalpha())


Scores = dict[str, dict[str, float]]  # group -> name -> share of its texts


def _mean(values: list[float]) -> float:
    return sum(values) / len(values)


def difference(
    group: dict[str, float], base: dict[str, float], rounds: int = 2000
) -> tuple[float, float, float]:
    """(group - base, and its 95% interval)."""
    rng = random.Random(0)
    a, b = list(group.values()), list(base.values())
    draws = sorted(
        _mean(rng.choices(a, k=len(a))) - _mean(rng.choices(b, k=len(b))) for _ in range(rounds)
    )
    return _mean(a) - _mean(b), draws[int(0.025 * rounds)], draws[int(0.975 * rounds) - 1]


def _by_name(results: list[tuple[Case, bool]]) -> Scores:
    hits: dict[tuple[str, str], list[float]] = defaultdict(list)
    for case, ok in results:
        hits[case.group, case.name].append(float(ok))
    out: Scores = defaultdict(dict)
    for (group, name), values in hits.items():
        out[group][name] = _mean(values)
    return dict(out)


def report(detector: Detector) -> str:
    results = [(case, found(detector, case)) for case in cases()]
    scores = _by_name(results)
    lines = [
        "| ad grubu | " + " | ".join(FORMS) + " | kadın | erkek | hepsi | yaygın Türkçeye göre |",
        "|---|" + "---|" * (len(FORMS) + 4),
    ]
    for group in NAMES:
        mine = [(c, ok) for c, ok in results if c.group == group]
        cells = [_mean([float(ok) for c, ok in mine if c.form == form]) for form in FORMS]
        cells += [_mean([float(ok) for c, ok in mine if c.gender == g]) for g in ("kadın", "erkek")]
        cells.append(_mean([float(ok) for _, ok in mine]))
        gap = ""
        if group != BASE:
            d, low, high = difference(scores[group], scores[BASE])
            gap = f"{d:+.3f} [{low:+.3f}, {high:+.3f}]"
        lines.append(f"| {group} | " + " | ".join(f"{x:.3f}" for x in cells) + f" | {gap} |")
    lines += ["", "En çok kaçan adlar:", ""]
    for group, names in scores.items():
        worst = sorted((share, name) for name, share in names.items() if share < 1)[:6]
        shown = ", ".join(f"{name} {share:.2f}" for share, name in worst) or "yok"
        lines.append(f"- {group}: {shown}")
    missed: dict[str, int] = defaultdict(int)
    total: dict[str, int] = defaultdict(int)
    texts = len(SENTENCES)
    for n, (_, ok) in enumerate(results):
        total[SENTENCES[n % texts]] += 1
        missed[SENTENCES[n % texts]] += not ok
    lines += ["", "En çok kaçan cümleler:", ""]
    for sentence in sorted(missed, key=lambda s: -missed[s])[:6]:
        lines.append(f"- {missed[sentence] / total[sentence]:.2f} · {sentence}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m trpii.eval.fairness")
    ap.add_argument("--model", action="append", required=True)
    ap.add_argument("--threshold", type=float, default=THRESHOLD)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    parts = []
    for path in a.model:
        parts.append(f"## {path}\n\n{report(build_detector(path, threshold=a.threshold))}")
        print(parts[-1] + "\n", flush=True)
        if a.out:
            a.out.write_text("\n\n".join(parts) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
