"""Benchmark metrics for span-level PII detection.

All functions take gold and predicted records keyed by id:
    {"id": ..., "text": ..., "spans": [{"start", "end", "label", "attrs"}]}

Reported metrics
  exact      span P/R/F1, (start, end, label) must match
  overlap    span P/R/F1, same label and any character overlap (forgives boundary errors)
  typeless   exact span match ignoring the label (fair across tools with other taxonomies)
  char_recall  share of gold PII characters covered by ANY predicted span (privacy view)
  doc_leak     share of documents with PII where at least one gold span is not fully covered
95% confidence intervals come from a document-level bootstrap.
"""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import Any

Span = dict[str, Any]
Record = dict[str, Any]


@dataclass
class PRF:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    def __iadd__(self, o: PRF) -> PRF:
        self.tp += o.tp
        self.fp += o.fp
        self.fn += o.fn
        return self


def _exact(gold: list[Span], pred: list[Span], typed: bool = True) -> PRF:
    key = (
        (lambda s: (s["start"], s["end"], s["label"]))
        if typed
        else (lambda s: (s["start"], s["end"]))
    )
    g, p = {key(s) for s in gold}, {key(s) for s in pred}
    return PRF(tp=len(g & p), fp=len(p - g), fn=len(g - p))


def _overlap(gold: list[Span], pred: list[Span]) -> PRF:
    """Greedy one-to-one matching of same-label spans that share at least one character."""
    used: set[int] = set()
    tp = 0
    for gs in gold:
        for j, ps in enumerate(pred):
            if j in used or ps["label"] != gs["label"]:
                continue
            if ps["start"] < gs["end"] and gs["start"] < ps["end"]:
                used.add(j)
                tp += 1
                break
    return PRF(tp=tp, fp=len(pred) - tp, fn=len(gold) - tp)


def _covered(pred: list[Span], n: int) -> list[bool]:
    mask = [False] * n
    for s in pred:
        for i in range(max(0, s["start"]), min(n, s["end"])):
            mask[i] = True
    return mask


@dataclass
class DocStats:
    exact: dict[str, PRF] = field(default_factory=lambda: defaultdict(PRF))
    overlap: dict[str, PRF] = field(default_factory=lambda: defaultdict(PRF))
    typeless: PRF = field(default_factory=PRF)
    gold_chars: int = 0
    covered_chars: int = 0
    has_pii: bool = False
    leaked: bool = False


def doc_stats(gold: Record, pred: Record) -> DocStats:
    gs, ps = gold["spans"], pred["spans"]
    st = DocStats()
    labels = {s["label"] for s in gs} | {s["label"] for s in ps}
    for lab in labels:
        g = [s for s in gs if s["label"] == lab]
        p = [s for s in ps if s["label"] == lab]
        st.exact[lab] += _exact(g, p)
        st.overlap[lab] += _overlap(g, p)
    st.typeless = _exact(gs, ps, typed=False)
    mask = _covered(ps, len(gold["text"]))
    for s in gs:
        cov = sum(mask[s["start"] : s["end"]])
        st.gold_chars += s["end"] - s["start"]
        st.covered_chars += cov
        if cov < s["end"] - s["start"]:
            st.leaked = True
    st.has_pii = bool(gs)
    return st


def aggregate(stats: Iterable[DocStats]) -> dict[str, Any]:
    exact: dict[str, PRF] = defaultdict(PRF)
    overlap: dict[str, PRF] = defaultdict(PRF)
    micro_e, micro_o, typeless = PRF(), PRF(), PRF()
    gold_chars = covered = docs_pii = docs_leak = 0
    for st in stats:
        for lab, v in st.exact.items():
            exact[lab] += v
            micro_e += v
        for lab, v in st.overlap.items():
            overlap[lab] += v
            micro_o += v
        typeless += st.typeless
        gold_chars += st.gold_chars
        covered += st.covered_chars
        docs_pii += st.has_pii
        docs_leak += st.leaked
    return {
        "micro_exact": micro_e,
        "micro_overlap": micro_o,
        "typeless": typeless,
        "per_label_exact": dict(exact),
        "per_label_overlap": dict(overlap),
        "char_recall": covered / gold_chars if gold_chars else 0.0,
        "doc_leak": docs_leak / docs_pii if docs_pii else 0.0,
        "n_docs": docs_pii,
    }


def _filter(rec: Record, drop_attrs: tuple[str, ...]) -> Record:
    if not drop_attrs:
        return rec
    keep = [s for s in rec["spans"] if not any(s.get("attrs", {}).get(a) for a in drop_attrs)]
    return {**rec, "spans": keep}


def evaluate(
    gold: list[Record],
    pred: list[Record],
    drop_attrs: tuple[str, ...] = (),
    bootstrap: int = 1000,
    seed: int = 0,
) -> dict[str, Any]:
    """Score `pred` against `gold`. Spans whose gold attrs include any of `drop_attrs`
    are removed from gold, and predictions overlapping them are ignored (neither TP nor FP)."""
    pmap = {r["id"]: r for r in pred}
    missing = [r["id"] for r in gold if r["id"] not in pmap]
    if missing:
        raise ValueError(f"{len(missing)} gold ids have no prediction, e.g. {missing[:3]}")
    stats = []
    for g in gold:
        p = pmap[g["id"]]
        if g["text"] != p["text"]:
            raise ValueError(f"text mismatch for {g['id']}")
        dropped = [s for s in g["spans"] if any(s.get("attrs", {}).get(a) for a in drop_attrs)]
        p_spans = [
            s
            for s in p["spans"]
            if not any(s["start"] < d["end"] and d["start"] < s["end"] for d in dropped)
        ]
        stats.append(doc_stats(_filter(g, drop_attrs), {**p, "spans": p_spans}))
    out = aggregate(stats)
    if bootstrap:
        out["ci"] = _bootstrap(stats, bootstrap, seed)
    return out


def _bootstrap(stats: list[DocStats], n: int, seed: int) -> dict[str, tuple[float, float]]:
    rng = random.Random(seed)
    getters: dict[str, Callable[[dict[str, Any]], float]] = {
        "micro_exact_f1": lambda a: a["micro_exact"].f1,
        "micro_overlap_f1": lambda a: a["micro_overlap"].f1,
        "typeless_f1": lambda a: a["typeless"].f1,
        "char_recall": lambda a: a["char_recall"],
        "doc_leak": lambda a: a["doc_leak"],
    }
    samples: dict[str, list[float]] = {k: [] for k in getters}
    for _ in range(n):
        agg = aggregate(rng.choices(stats, k=len(stats)))
        for k, f in getters.items():
            samples[k].append(f(agg))
    ci = {}
    for k, vals in samples.items():
        vals.sort()
        ci[k] = (vals[int(0.025 * n)], vals[min(n - 1, int(0.975 * n))])
    return ci
