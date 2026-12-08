"""Run a fine-tuned token classifier over text, with sliding windows for long inputs."""

from __future__ import annotations

from typing import Any

from trpii.model.bio import TAGS, spans_from_tags, trim
from trpii.types import Span

DEFAULT_LABELS = frozenset({"KISI", "KURUM", "ADRES"})


class ModelDetector:
    def __init__(
        self,
        path: str,
        device: str | None = None,
        max_len: int = 256,
        stride: int = 64,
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
        self.labels = labels  # None = keep every label the model predicts

    def predict_spans(self, text: str) -> list[dict[str, Any]]:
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
        offsets = enc.pop("offset_mapping").tolist()
        enc.pop("overflow_to_sample_mapping", None)
        with torch.no_grad():
            logits = self.model(**{k: v.to(self.device) for k, v in enc.items()}).logits
        probs = logits.softmax(-1)
        best_p, best_t = probs.max(-1)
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
                    chosen[key] = (centrality, int(best_t[w, i]), float(best_p[w, i]))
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


__all__ = ["TAGS", "ModelDetector"]
