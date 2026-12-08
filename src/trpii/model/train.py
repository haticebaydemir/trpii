"""Fine-tune a token classifier (default BERTurk) on trpii JSONL data.

    python -m trpii.model.train data/generated/train_clean.jsonl --out models/berturk-v1

Validation is split by template, so refilled copies of one template never sit on
both sides. Low-memory defaults fit a 4 GB GPU (batch 8 x accumulation 2, fp16).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path
from typing import Any

from trpii.model.bio import TAGS, tags_for


def load(paths: list[Path]) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    for p in paths:
        with p.open(encoding="utf-8") as f:
            recs += [json.loads(line) for line in f if line.strip()]
    return recs


def group_key(rec: dict[str, Any]) -> str:
    tpl = rec.get("meta", {}).get("template") or rec["text"]
    return hashlib.sha1(" ".join(tpl.lower().split()).encode("utf-8")).hexdigest()


def split_by_template(
    recs: list[dict[str, Any]], val_frac: float, seed: int
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    keys = sorted({group_key(r) for r in recs})
    random.Random(seed).shuffle(keys)
    val_keys = set(keys[: max(1, int(len(keys) * val_frac))]) if val_frac > 0 else set()
    train = [r for r in recs if group_key(r) not in val_keys]
    val = [r for r in recs if group_key(r) in val_keys]
    return train, val


def encode(recs: list[dict[str, Any]], tok: Any, max_len: int, stride: int) -> list[dict[str, Any]]:
    feats = []
    for r in recs:
        enc = tok(
            r["text"],
            truncation=True,
            max_length=max_len,
            stride=stride,
            return_overflowing_tokens=True,
            return_offsets_mapping=True,
        )
        for w in range(len(enc["input_ids"])):
            offs = [tuple(o) for o in enc["offset_mapping"][w]]
            feats.append(
                {
                    "input_ids": enc["input_ids"][w],
                    "attention_mask": enc["attention_mask"][w],
                    "labels": tags_for(offs, r["spans"]),
                }
            )
    return feats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="trpii token classifier eğitimi")
    ap.add_argument("data", nargs="+", type=Path)
    ap.add_argument("--model", default="dbmdz/bert-base-turkish-cased")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--epochs", type=float, default=4)
    ap.add_argument("--bs", type=int, default=8)
    ap.add_argument("--accum", type=int, default=2)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--max-len", type=int, default=256)
    ap.add_argument("--stride", type=int, default=64)
    ap.add_argument("--val-frac", type=float, default=0.1)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-fp16", action="store_true", help="fp16 kapalı (NaN görürsen)")
    a = ap.parse_args(argv)

    import torch
    from transformers import (
        AutoModelForTokenClassification,
        AutoTokenizer,
        DataCollatorForTokenClassification,
        Trainer,
        TrainingArguments,
        set_seed,
    )

    set_seed(a.seed)
    recs = load(a.data)
    train_recs, val_recs = split_by_template(recs, a.val_frac, a.seed)
    print(f"{len(recs)} örnek · train {len(train_recs)} · val {len(val_recs)} (şablona göre)")

    tok = AutoTokenizer.from_pretrained(a.model)
    model = AutoModelForTokenClassification.from_pretrained(
        a.model,
        num_labels=len(TAGS),
        id2label=dict(enumerate(TAGS)),
        label2id={t: i for i, t in enumerate(TAGS)},
    )
    train_ds = encode(train_recs, tok, a.max_len, a.stride)
    val_ds = encode(val_recs, tok, a.max_len, a.stride)
    cuda = torch.cuda.is_available()
    print(f"cihaz: {torch.cuda.get_device_name(0) if cuda else 'CPU'}")

    args = TrainingArguments(
        output_dir=str(a.out / "checkpoints"),
        num_train_epochs=a.epochs,
        per_device_train_batch_size=a.bs,
        per_device_eval_batch_size=a.bs * 2,
        gradient_accumulation_steps=a.accum,
        learning_rate=a.lr,
        weight_decay=0.01,
        warmup_steps=max(1, int(0.1 * a.epochs * len(train_ds) / (a.bs * a.accum))),
        lr_scheduler_type="linear",
        eval_strategy="epoch" if val_ds else "no",
        save_strategy="epoch" if val_ds else "no",
        load_best_model_at_end=bool(val_ds),
        metric_for_best_model="eval_loss",
        save_total_limit=1,
        save_only_model=True,  # no optimizer state: ~0.9 GB less disk per checkpoint
        logging_steps=20,
        fp16=cuda and not a.no_fp16,
        report_to=[],
        seed=a.seed,
        dataloader_num_workers=0,
    )
    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=train_ds,
        eval_dataset=val_ds or None,
        data_collator=DataCollatorForTokenClassification(tok),
    )
    trainer.train()
    a.out.mkdir(parents=True, exist_ok=True)
    trainer.save_model(str(a.out))
    tok.save_pretrained(str(a.out))

    if val_recs:
        from trpii.eval.metrics import evaluate
        from trpii.eval.run import report
        from trpii.model.infer import ModelDetector

        det = ModelDetector(str(a.out), max_len=a.max_len, stride=a.stride, labels=None)
        pred = [{**r, "spans": det.predict_spans(r["text"])} for r in val_recs]
        res = evaluate(val_recs, pred, bootstrap=200)
        table = report(res, f"doğrulama (sentetik, {len(val_recs)} örnek, yalnız model)")
        (a.out / "val_report.md").write_text(table + "\n", encoding="utf-8")
        print(table)
    print(f"model kaydedildi: {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
