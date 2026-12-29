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
Windows = list[Any]  # for every window an array: tokens x tags, probabilities


class SpanModel(Protocol):
    def detect(self, text: str) -> list[Span]: ...


class _Detector:
    """Turns the probabilities of every token into spans. Subclasses run the network."""

    labels: frozenset[str] | None = DEFAULT_LABELS  # None = keep every label
    # A token is normally marked when a personal label is its most likely tag. With a threshold,
    # it is also marked when the personal labels together reach it: 0.1 finds more, and masks
    # more words that are not personal. None: only the most likely tag counts.
    threshold: float | None = None

    def probabilities(self, text: str) -> tuple[Offsets, Windows]:
        """For every window: character offsets and tag probabilities of its tokens."""
        raise NotImplementedError

    def _best(self, window: Any) -> tuple[list[int], list[float]]:
        """The tag of every token of a window, and its probability."""
        tags = window.argmax(-1)
        if self.threshold is not None:
            kept = [i for i, t in enumerate(TAGS) if t != "O" and self._keeps(t[2:])]
            personal = window[:, kept]
            missed = [i for i, t in enumerate(tags.tolist()) if t not in kept]
            for i in missed:
                if personal[i].sum() >= self.threshold:
                    tags[i] = kept[int(personal[i].argmax())]
        return tags.tolist(), [float(window[i, t]) for i, t in enumerate(tags.tolist())]

    def _keeps(self, label: str) -> bool:
        return self.labels is None or label in self.labels

    def predict_spans(self, text: str) -> list[dict[str, Any]]:
        offsets, windows = self.probabilities(text)
        # each char-offset token keeps the prediction from the window where it is most central
        chosen: dict[tuple[int, int], tuple[float, int, float]] = {}
        for offs, window in zip(offsets, windows, strict=True):
            n = len(offs)
            tags, probs = self._best(window)
            for i, (a, b) in enumerate(offs):
                if a == b:
                    continue
                centrality = min(i, n - 1 - i)
                key = (a, b)
                if key not in chosen or centrality > chosen[key][0]:
                    chosen[key] = (centrality, tags[i], probs[i])
        keys = sorted(chosen)
        spans = spans_from_tags(keys, [chosen[k][1] for k in keys], [chosen[k][2] for k in keys])
        spans = [s for s in trim(text, spans) if self._keeps(s["label"])]
        # One letter alone is not a name ("N'aber", "M-R-I").
        spans = [s for s in spans if sum(c.isalnum() for c in text[s["start"] : s["end"]]) > 1]
        spans = [s for s in spans if not _is_particle(text, s["start"], s["end"])]
        return spans if self.threshold is None else _whole_words(text, spans)

    def detect(self, text: str) -> list[Span]:
        return [
            Span(s["start"], s["end"], s["label"], s["score"], "model")
            for s in self.predict_spans(text)
        ]


_PARTICLES = {"ve", "da", "de", "ki", "mi", "mı", "ile"}


def _is_particle(text: str, start: int, end: int) -> bool:
    """A suffix after an apostrophe or a small word alone: "Kadıköy'[de]", "Ayşe [ve] ..."."""
    word = text[start:end]
    if not word.isalpha() or not word.islower():
        return False
    after_apostrophe = start > 1 and text[start - 1] in "'’" and text[start - 2].isalnum()
    return word in _PARTICLES or (after_apostrophe and len(word) <= 5)


def _whole_words(text: str, spans: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Widen spans that begin or end inside a word, and join those that then touch."""
    out: list[dict[str, Any]] = []
    for s in spans:
        a, b = s["start"], s["end"]
        while a and text[a - 1].isalnum() and text[a].isalnum():
            a -= 1
        while b < len(text) and text[b].isalnum() and text[b - 1].isalnum():
            b += 1
        if out and a < out[-1]["end"]:
            out[-1]["end"] = max(b, out[-1]["end"])
        else:
            out.append({**s, "start": a, "end": b})
    return out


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

    def probabilities(self, text: str) -> tuple[Offsets, Windows]:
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
        return offsets, list(logits.float().softmax(-1).cpu().numpy())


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

    def probabilities(self, text: str) -> tuple[Offsets, Windows]:
        # One window at a time: on a processor this is faster than a padded batch, and the INT8
        # model, which scales by the largest value of its input, does not depend on the padding.
        np = self.np
        first = self.tok.encode(text)
        offsets, windows = [], []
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
            offsets.append(window.offsets)
            windows.append(probs / probs.sum(-1, keepdims=True))
        return offsets, windows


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


def load_model(path: str, threshold: float | None = None) -> SpanModel:
    """PyTorch or ONNX, depending on what the folder holds.

    A Hugging Face name uses PyTorch when it is installed, and ONNX otherwise.
    """
    if Path(path).is_dir():
        use_onnx = (Path(path) / "model.onnx").is_file()
    else:
        use_onnx = find_spec("torch") is None or find_spec("transformers") is None
    model = OnnxDetector(path) if use_onnx else ModelDetector(path)
    model.threshold = threshold
    return model


__all__ = ["TAGS", "ModelDetector", "OnnxDetector", "SpanModel", "load_model"]
