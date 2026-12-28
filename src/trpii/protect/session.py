"""One conversation's masking state: mask what goes to the LLM, restore what comes back.

    session = Session(model_path="models/berturk-v4")
    prompt = session.mask("Ben Ahmet Yılmaz, numaram 05321234567")
    # "Ben [KISI_1], numaram [TELEFON_1]"
    answer = session.restore("Merhaba [KISI_1]!")
    # "Merhaba Ahmet Yılmaz!"

The vault lives in memory only; it is never written to disk or shown in ``repr``.
Without a model only structured types are found, so names, organisations and addresses
stay in the text.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from trpii.detect import detect
from trpii.protect.tokens import OPEN_TAIL_RE, TOKEN_RE, Key, key_of, make
from trpii.resolve.merge import resolve
from trpii.types import Span

Detector = Callable[[str], list[Span]]


def build_detector(model_path: str | None = None) -> Detector:
    """Rules only, or rules plus the fine-tuned model when a path is given."""
    if model_path is None:
        return detect
    from trpii.model.infer import ModelDetector

    model = ModelDetector(model_path)
    return lambda text: resolve(detect(text) + model.detect(text))


@dataclass(frozen=True)
class AuditReport:
    """Personal data found in plain text in an LLM answer that was not restored yet."""

    leaked: tuple[Span, ...]  # values we had masked: the model should not know them
    new: tuple[Span, ...]  # values the model produced itself

    @property
    def clean(self) -> bool:
        return not self.leaked and not self.new


class Session:
    def __init__(
        self,
        model_path: str | None = None,
        *,
        detector: Detector | None = None,
        labels: Iterable[str] | None = None,
        allow: Iterable[str] = (),
    ) -> None:
        """
        labels: mask only these types (default: all).
        allow: exact values that are never masked, e.g. {"SGK", "e-Devlet"}.
        """
        if model_path is not None and detector is not None:
            raise ValueError("give model_path or detector, not both")
        self._detect = detector or build_detector(model_path)
        self._labels = frozenset(labels) if labels is not None else None
        self._allow = frozenset(allow)
        self._token_of: dict[tuple[str, str], str] = {}
        self._value_of: dict[Key, str] = {}
        self._label_of: dict[str, str] = {}
        self._reserved: set[Key] = set()
        self._next: Counter[str] = Counter()

    def __repr__(self) -> str:
        counts = Counter(label for label, _ in self._value_of)
        return f"Session({dict(sorted(counts.items()))})"

    @property
    def vault(self) -> dict[str, str]:
        """A copy of placeholder -> original value. Contains personal data: do not log it."""
        return {make(*key): value for key, value in self._value_of.items()}

    # ---------------------------------------------------------------- mask

    def mask(self, text: str) -> str:
        """Replace personal data with placeholders. The same value always gets the same one."""
        # Text that already looks like a placeholder must not be mistaken for ours later.
        for m in TOKEN_RE.finditer(text):
            if key_of(m) not in self._value_of:
                self._reserved.add(key_of(m))

        spans = self._wanted(text)
        for s in spans:
            self._token(s.label, text[s.start : s.end])
        spans = self._add_repeats(text, spans)

        out, pos = [], 0
        for s in spans:
            out += [text[pos : s.start], self._token(s.label, text[s.start : s.end])]
            pos = s.end
        return "".join([*out, text[pos:]])

    def _wanted(self, text: str) -> list[Span]:
        return [
            s
            for s in sorted(self._detect(text), key=lambda s: s.start)
            if (self._labels is None or s.label in self._labels)
            and text[s.start : s.end] not in self._allow
        ]

    def _token(self, label: str, value: str) -> str:
        known = self._token_of.get((label, value))
        if known is not None:
            return known
        self._next[label] += 1
        while (label, self._next[label]) in self._reserved:
            self._next[label] += 1
        key = (label, self._next[label])
        token = make(*key)
        m = TOKEN_RE.fullmatch(token)
        if m is None or key_of(m) != key:
            raise ValueError(f"label cannot be used in a placeholder: {label!r}")
        self._token_of[(label, value)] = token
        self._value_of[key] = value
        self._label_of.setdefault(value, label)
        return token

    def _add_repeats(self, text: str, spans: list[Span]) -> list[Span]:
        """Also mask verbatim repeats of known values that the detector missed.

        Single plain words are skipped: "Umut" the person must not mask "umut" the hope.
        """
        values = [v for v in self._label_of if re.search(r"[\s\d@]", v) and v in text]
        if not values:
            return spans
        values.sort(key=len, reverse=True)
        pattern = "|".join(map(re.escape, values))
        found = list(spans)
        for m in re.finditer(rf"(?<!\w)(?:{pattern})(?!\w)", text):
            if all(m.end() <= s.start or s.end <= m.start() for s in spans):
                found.append(Span(m.start(), m.end(), self._label_of[m.group()], 1.0, "vault"))
        return sorted(found, key=lambda s: s.start)

    # ------------------------------------------------------------- restore

    def restore(self, text: str) -> str:
        """Put the original values back. Unknown placeholders are left as they are."""
        return TOKEN_RE.sub(lambda m: self._value_of.get(key_of(m), m.group()), text)

    def stream(self) -> StreamRestorer:
        """A restorer for answers that arrive in pieces."""
        return StreamRestorer(self)

    def audit(self, text: str) -> AuditReport:
        """Check a raw LLM answer (before ``restore``) for personal data in plain text."""
        leaked: list[Span] = []
        new: list[Span] = []
        for s in self._add_repeats(text, self._wanted(text)):
            (leaked if text[s.start : s.end] in self._label_of else new).append(s)
        return AuditReport(tuple(leaked), tuple(new))


class StreamRestorer:
    """Restore a streamed answer; a placeholder split between chunks is held until complete.

    stream = session.stream()
    for chunk in chunks:
        print(stream.feed(chunk), end="")
    print(stream.flush())
    """

    def __init__(self, session: Session) -> None:
        self._session = session
        self._buffer = ""

    def feed(self, chunk: str) -> str:
        self._buffer += chunk
        tail = OPEN_TAIL_RE.search(self._buffer)
        cut = tail.start() if tail else len(self._buffer)
        ready, self._buffer = self._buffer[:cut], self._buffer[cut:]
        return self._session.restore(ready)

    def flush(self) -> str:
        """Return what is still held back. Call once, when the answer has ended."""
        rest, self._buffer = self._buffer, ""
        return self._session.restore(rest)
