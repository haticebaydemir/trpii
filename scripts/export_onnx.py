"""Export the PyTorch model to ONNX, as FP32 and INT8, and check the result.

Runs outside the project environment, with fixed versions:

    uv run --no-project --python 3.12 --with torch==2.16.0 --with transformers==5.27.1 \
        --with onnx==1.24.0 --with onnxscript==0.7.2 --with onnxruntime==1.32.0 \
        scripts/export_onnx.py models/berturk-v4

Writes models/berturk-v4-onnx and models/berturk-v4-int8.
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path
from typing import Any

import numpy as np
import onnx
import onnxruntime as ort
import torch
from onnxruntime.quantization import QuantType, quantize_dynamic
from transformers import AutoModelForTokenClassification, AutoTokenizer

NAMES = ["input_ids", "attention_mask", "token_type_ids"]


class Logits(torch.nn.Module):
    def __init__(self, model: Any) -> None:
        super().__init__()
        self.model = model

    def forward(self, input_ids: Any, attention_mask: Any, token_type_ids: Any) -> Any:
        return self.model(
            input_ids=input_ids, attention_mask=attention_mask, token_type_ids=token_type_ids
        ).logits


def example(tok: Any, texts: list[str]) -> tuple[torch.Tensor, ...]:
    enc = tok(texts, padding=True, return_tensors="pt")
    ids, mask = enc["input_ids"], enc["attention_mask"]
    return ids, mask, torch.zeros_like(ids)


def compare(path: Path, model: Logits, batch: tuple[torch.Tensor, ...]) -> tuple[float, float]:
    """Largest difference of a logit, and the share of tokens that get the same tag."""
    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    feed = {n: t.numpy() for n, t in zip(NAMES, batch, strict=True)}
    [got] = session.run(["logits"], feed)
    with torch.no_grad():
        want = model(*batch).numpy()
    real = batch[1].numpy().astype(bool)
    difference = float(np.abs(got - want)[real].max())
    return difference, float((got.argmax(-1) == want.argmax(-1))[real].mean())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", type=Path)
    a = ap.parse_args()
    fp32 = a.model.with_name(a.model.name + "-onnx")
    int8 = a.model.with_name(a.model.name + "-int8")
    tok = AutoTokenizer.from_pretrained(a.model)
    model = Logits(AutoModelForTokenClassification.from_pretrained(a.model, dtype=torch.float32))
    model.eval()

    for folder in (fp32, int8):
        folder.mkdir(parents=True, exist_ok=True)
        for name in ("config.json", "tokenizer.json", "tokenizer_config.json"):
            shutil.copy(a.model / name, folder / name)

    batch = example(tok, ["Merhaba, ben Ayşe Kaya.", "Akbank hesabım için arıyorum, teşekkürler."])
    axes = {0: torch.export.Dim("windows"), 1: torch.export.Dim("tokens", max=512)}
    program = torch.onnx.export(
        model,
        batch,
        input_names=NAMES,
        output_names=["logits"],
        dynamic_shapes=(axes, axes, axes),
        dynamo=True,
    )
    program.save(str(fp32 / "model.onnx"), external_data=False)
    onnx.checker.check_model(str(fp32 / "model.onnx"))
    # Unsigned weights. Processors without VNNI (Intel before about 2019) overflow while
    # multiplying signed 8-bit weights, and the model gives wrong tags without any error.
    # Signed 7-bit weights are safe too, but were less accurate (dev F1 0.965 against 0.982).
    quantize_dynamic(
        fp32 / "model.onnx", int8 / "model.onnx", weight_type=QuantType.QUInt8, per_channel=True
    )

    # Other sizes than the export example: one long window, and several short ones.
    words = "Numaram 0532 123 45 67, adım Mehmet Öztürk, Ankara'da oturuyorum. "
    for title, texts in (("uzun", [words * 8]), ("çoklu", [words, "Merhaba", words * 3])):
        check = example(tok, texts)
        for folder in (fp32, int8):
            difference, same = compare(folder / "model.onnx", model, check)
            print(
                f"{folder.name} · {title}: en büyük fark {difference:.4f}, "
                f"aynı etiket %{100 * same:.1f}"
            )
            if folder == fp32 and difference > 1e-2:
                raise SystemExit("ONNX modeli PyTorch ile aynı sonucu vermiyor")
            if folder == int8 and same < 0.9:
                (int8 / "model.onnx").unlink()
                raise SystemExit("INT8 modeli bu işlemcide yanlış sonuç veriyor, silindi")
    for folder in (fp32, int8):
        size = (folder / "model.onnx").stat().st_size / 1e6
        print(f"{folder}: {size:.0f} MB")


if __name__ == "__main__":
    main()
