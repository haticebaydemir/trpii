"""End-to-end smoke test with a tiny randomly initialised BERT (no download)."""

import json
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")


def _tiny_model(path: Path, texts: list[str]) -> None:
    from tokenizers import Tokenizer, models, normalizers, pre_tokenizers, trainers

    tk = Tokenizer(models.WordPiece(unk_token="[UNK]"))
    tk.normalizer = normalizers.BertNormalizer(lowercase=False)
    tk.pre_tokenizer = pre_tokenizers.BertPreTokenizer()
    tk.train_from_iterator(
        texts,
        trainers.WordPieceTrainer(
            vocab_size=300, special_tokens=["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]"]
        ),
    )
    from tokenizers.processors import TemplateProcessing

    tk.post_processor = TemplateProcessing(
        single="[CLS] $A [SEP]",
        special_tokens=[("[CLS]", tk.token_to_id("[CLS]")), ("[SEP]", tk.token_to_id("[SEP]"))],
    )
    fast = transformers.PreTrainedTokenizerFast(
        tokenizer_object=tk,
        unk_token="[UNK]",
        pad_token="[PAD]",
        cls_token="[CLS]",
        sep_token="[SEP]",
        mask_token="[MASK]",
    )
    fast.save_pretrained(path)
    cfg = transformers.BertConfig(
        vocab_size=fast.vocab_size,
        hidden_size=32,
        num_hidden_layers=1,
        num_attention_heads=2,
        intermediate_size=64,
        max_position_embeddings=128,
    )
    transformers.BertModel(cfg).save_pretrained(path)


def test_train_and_predict(tmp_path: Path) -> None:
    from trpii.model.infer import ModelDetector
    from trpii.model.train import main

    recs = []
    for i in range(40):
        name = ["Ali Kaya", "Ayşe Demir", "Mehmet Öz", "Zeynep Ak"][i % 4]
        text = f"Merhaba {name}, siparişiniz {i} yola çıktı."
        recs.append(
            {
                "id": str(i),
                "text": text,
                "spans": [{"start": 8, "end": 8 + len(name), "label": "KISI"}],
                "meta": {"template": f"t{i % 10}"},
            }
        )
    data = tmp_path / "d.jsonl"
    data.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in recs), encoding="utf-8")
    base = tmp_path / "base"
    _tiny_model(base, [r["text"] for r in recs])
    out = tmp_path / "m"
    assert (
        main(
            [
                str(data),
                "--model",
                str(base),
                "--out",
                str(out),
                "--epochs",
                "1",
                "--max-len",
                "32",
                "--stride",
                "8",
            ]
        )
        == 0
    )
    assert (out / "val_report.md").exists()
    det = ModelDetector(str(out), device="cpu", max_len=16, stride=4)
    long_text = " ".join(r["text"] for r in recs[:5])  # forces several windows
    for s in det.detect(long_text):
        assert 0 <= s.start < s.end <= len(long_text)
