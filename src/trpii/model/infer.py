"""Run a fine-tuned token classifier over text, with sliding windows for long inputs.

Two backends give the same spans: ``ModelDetector`` needs PyTorch, ``OnnxDetector`` only
onnxruntime and tokenizers. ``load_model`` picks one.
"""

from __future__ import annotations

from importlib.util import find_spec
from pathlib import Path
from typing import Any, Protocol

from trpii.model.bio import TAGS, spans_from_tags, trim
from trpii.types import Span

DEFAULT_LABELS = frozenset({"KISI", "KURUM", "ADRES"})
MAX_LEN, STRIDE = 256, 64

Offsets = list[list[tuple[int, int]]]


class SpanModel(Protocol):
    def detect(self, text: str) -> list[Span]: ...


class _Detector:
    """Turns the predicted tag of every token into spans. Subclasses run the network."""

    labels: frozenset[str] | None = DEFAULT_LABELS  # None = keep every label

    def _predict(self, text: str) -> tuple[Offsets, list[list[int]], list[list[float]]]:
        """For every window and token: character offsets, best tag, its probability."""
        raise NotImplementedError

    def predict_spans(self, text: str) -> list[dict[str, Any]]:
        offsets, best_t, best_p = self._predict(text)
        # each char-offset token keeps the prediction from the window where it is most central
        chosen: dict[tuple[int, int], tuple[float, int, float]] = {}
        for w, offs in enumerate(offsets):
            n = len(offs)
            for i, (a, b) in enumerate(offs):
                if a == b:
                    continue
                centrality = min(i, n - 1 - i)
                key = (a, b)
                if key not in chosen or centrality > chosen[key][0]:
                    chosen[key] = (centrality, best_t[w][i], best_p[w][i])
        keys = sorted(chosen)
        spans = spans_from_tags(keys, [chosen[k][1] for k in keys], [chosen[k][2] for k in keys])
        spans = trim(text, spans)
        if self.labels is not None:
            spans = [s for s in spans if s["label"] in self.labels]
        return spans

    def detect(self, text: str) -> list[Span]:
        return [
            Span(s["start"], s["end"], s["label"], s["score"], "model")
            for s in self.predict_spans(text)
        ]


class ModelDetector(_Detector):
    def __init__(
        self,
        path: str,
        device: str | None = None,
        max_len: int = MAX_LEN,
        stride: int = STRIDE,
        labels: frozenset[str] | None = DEFAULT_LABELS,
    ) -> None:
        import torch
        from transformers import AutoModelForTokenClassification, AutoTokenizer

        self.torch = torch
        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.tok = AutoTokenizer.from_pretrained(path)
        self.model = AutoModelForTokenClassification.from_pretrained(path).to(self.device)
        self.model.eval()
        self.max_len, self.stride = max_len, stride
        self.labels = labels

    def _predict(self, text: str) -> tuple[Offsets, list[list[int]], list[list[float]]]:
        torch = self.torch
        enc = self.tok(
            text,
            truncation=True,
            max_length=self.max_len,
            stride=self.stride,
            return_overflowing_tokens=True,
            return_offsets_mapping=True,
            padding=True,
            return_tensors="pt",
        )
        offsets = [[(a, b) for a, b in w] for w in enc.pop("offset_mapping").tolist()]
        enc.pop("overflow_to_sample_mapping", None)
        with torch.no_grad():
            logits = self.model(**{k: v.to(self.device) for k, v in enc.items()}).logits
        best_p, best_t = logits.softmax(-1).max(-1)
        return offsets, best_t.tolist(), best_p.tolist()


class OnnxDetector(_Detector):
    """The same model exported with scripts/export_onnx.py. Runs on the CPU."""

    def __init__(
        self,
        path: str,
        max_len: int = MAX_LEN,
        stride: int = STRIDE,
        labels: frozenset[str] | None = DEFAULT_LABELS,
        threads: int = 0,
    ) -> None:
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        folder = _onnx_folder(path)
        self.np = np
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads  # 0: as many as there are cores
        self.session = ort.InferenceSession(
            str(folder / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self.inputs = {i.name for i in self.session.get_inputs()}
        self.tok = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tok.enable_truncation(max_len, stride=stride)
        self.tok.no_padding()
        self.labels = labels

    def _predict(self, text: str) -> tuple[Offsets, list[list[int]], list[list[float]]]:
        # One window at a time: on a processor this is faster than a padded batch, and the INT8
        # model, which scales by the largest value of its input, does not depend on the padding.
        np = self.np
        first = self.tok.encode(text)
        offsets, best_t, best_p = [], [], []
        for window in [first, *first.overflowing]:
            ids = np.array([window.ids], dtype=np.int64)
            feed = {
                "input_ids": ids,
                "attention_mask": np.ones_like(ids),
                "token_type_ids": np.zeros_like(ids),
            }
            [logits] = self.session.run(
                ["logits"], {k: v for k, v in feed.items() if k in self.inputs}
            )
            scores = logits[0] - logits[0].max(-1, keepdims=True)
            probs = np.exp(scores)
            probs /= probs.sum(-1, keepdims=True)
            offsets.append(window.offsets)
            best_t.append(probs.argmax(-1).tolist())
            best_p.append(probs.max(-1).tolist())
        return offsets, best_t, best_p


def _onnx_folder(path: str) -> Path:
    """The folder with model.onnx: ``path``, its "onnx" subfolder, or from Hugging Face."""
    folder = Path(path)
    if not folder.is_dir():
        from huggingface_hub import snapshot_download

        folder = Path(snapshot_download(path, allow_patterns=["onnx/*"]))
    for candidate in (folder, folder / "onnx"):
        if (candidate / "model.onnx").is_file():
            return candidate
    raise FileNotFoundError(f"model.onnx not found in {path}")


def load_model(path: str) -> SpanModel:
    """PyTorch or ONNX, depending on what the folder holds.

    A Hugging Face name uses PyTorch when it is installed, and ONNX otherwise.
    """
    if Path(path).is_dir():
        use_onnx = (Path(path) / "model.onnx").is_file()
    else:
        use_onnx = find_spec("torch") is None or find_spec("transformers") is None
    return OnnxDetector(path) if use_onnx else ModelDetector(path)


__all__ = ["TAGS", "ModelDetector", "OnnxDetector", "SpanModel", "load_model"]
