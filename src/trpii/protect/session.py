"""One conversation's masking state: mask what goes to the LLM, restore what comes back.

    session = Session(model_path="models/berturk-v4")
    prompt = session.mask("Ben Ahmet Yılmaz, numaram 05321234567")
    # "Ben [KISI_1], numaram [TELEFON_1]"
    answer = session.restore("Merhaba [KISI_1]!")
    # "Merhaba Ahmet Yılmaz!"

The vault lives in memory only; it is never written to disk or shown in ``repr``.
Without a model only structured types and well-known organisations are found, so names,
addresses and other organisations stay in the text.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from collections import Counter, deque
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from threading import Lock

from trpii.detect.lexicon.terms import term_finder
from trpii.detect.rules.split import SOURCE, split_numbers
from trpii.normalize.fold import fold
from trpii.pipeline import THRESHOLD, Detector, build_detector
from trpii.protect.links import Links, open_link
from trpii.protect.people import People, relation
from trpii.protect.suffix import fit
from trpii.protect.tokens import (
    ANY_TOKEN_RE,
    OPEN_TAIL_RE,
    TOKEN_AND_SUFFIX_RE,
    TOKEN_RE,
    Key,
    key_of,
    suffix_of,
)
from trpii.protect.writer import writer_of
from trpii.resolve.merge import resolve
from trpii.types import Span, check_labels, check_list

# No example such as "[KISI_1]": small LLMs copied it into their answers.
INSTRUCTIONS = """\
Metindeki kişisel veriler, köşeli parantez içinde türü ve numarası yazan yer tutucularla \
değiştirildi.
- Yalnızca metinde gördüğün yer tutucuları kullan ve parantezleriyle, harfi harfine aynen yaz. \
Metinde olmayan yer tutucu yazma, gerçek değeri tahmin etme.
- Numarası aynı olan kişi yer tutucuları aynı kişidir: sonu _AD olan kişinin adı, _SOYAD olan \
soyadı, _TAM olan tam adıdır.
- Ekleri parantezden sonra kesme işaretiyle ayır.
- Metinde olmayan yeni bir numara uydurma."""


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
        terms: Iterable[str] = (),
        link_people: bool = True,
        speech: bool = False,
        fit_suffixes: bool = True,
        threshold: float | None = THRESHOLD,
        links: Iterable[str] = (),
    ) -> None:
        """
        labels: mask only these types (default: all).
        allow: exact values that are never masked, e.g. {"SGK", "e-Devlet"}.
        terms: your own words to mask as OZEL, e.g. {"Proje Atlas"}, in any letter case.
        link_people: give "Ahmet Yılmaz" and "Ahmet" the same number (see protect/people.py).
        speech: the texts are speech transcripts (see detect/rules/transcript.py).
        threshold: 0 to 1; a low value leaks less and masks more (see pipeline.build_detector).
        links: sites whose links may hold original values, e.g. {"firma.com.tr"}. In other links
            of an answer placeholders are left as they are (see protect/links.py).
        fit_suffixes: when restoring, turn "[KISI_1]'a" into "Ayşe'ye" and not "Ayşe'a". A form
            that stood in a text we masked is not touched, so restore(mask(text)) == text.
        """
        if model_path is not None and detector is not None:
            raise ValueError("give model_path or detector, not both")
        if detector is not None and (speech or threshold != THRESHOLD):
            raise ValueError("speech and threshold have no effect on your own detector")
        for name, given in (("labels", labels), ("allow", allow), ("terms", terms)):
            check_list(name, given)
        if labels is not None:
            labels = list(labels)
            if detector is None:  # your own detector may have other types
                check_labels(labels)
        self._detect = detector or build_detector(model_path, speech=speech, threshold=threshold)
        self._labels = frozenset(labels) if labels is not None else None
        self._allow = frozenset(allow)
        self._terms = term_finder(terms)
        self._people = People() if link_people else None
        self._fit_suffixes = fit_suffixes
        self._links = Links(links)
        self._written: set[tuple[Key, str]] = set()  # suffixes as the user wrote them
        self._token_of: dict[tuple[str, str], str] = {}
        self._value_of: dict[Key, str] = {}
        self._label_of: dict[str, str] = {}
        self._reserved: set[tuple[str, int]] = set()
        self._next: Counter[str] = Counter()
        self._recent: deque[str] = deque(maxlen=12)  # for numbers split over messages
        self._pieces: dict[str, list[Span]] = {}  # the same, when the conversation is known
        self._lock = Lock()  # a server may get two messages of one conversation at once

    def __repr__(self) -> str:
        counts = Counter(label for label, _ in {k[:2] for k in self._value_of})
        return f"Session({dict(sorted(counts.items()))})"

    @property
    def vault(self) -> dict[str, str]:
        """A copy of placeholder -> original value. Contains personal data: do not log it."""
        return {str(key): value for key, value in self._value_of.items()}

    # ---------------------------------------------------------------- mask

    def mask(self, text: str) -> str:
        """Replace personal data with placeholders. The same value always gets the same one."""
        return self.mask_with_spans(text)[0]

    def mask_with_spans(self, text: str) -> tuple[str, list[Span]]:
        """Like ``mask``, and also return the masked spans (offsets into the original text)."""
        with self._lock:
            return self._mask(text)

    def look_ahead(self, texts: Sequence[str]) -> None:
        """Tell the session a whole conversation before masking its messages one by one.

        Then a number split over messages ("0532" ... "123" ... "45 67") is masked from its first
        piece on. Without this, pieces are masked from the moment the number is recognised.
        """
        with self._lock:
            for text, pieces in zip(texts, split_numbers(texts), strict=True):
                if pieces:
                    self._pieces[text] = pieces

    def _split(self, text: str) -> list[Span]:
        self._recent.append(text if len(text) <= 2000 else "")
        if len(text) > 2000:
            return self._pieces.get(text, [])
        return self._pieces.get(text, []) + split_numbers(self._recent)[-1]

    def _mask(self, text: str) -> tuple[str, list[Span]]:
        # Text that already looks like a placeholder must not be mistaken for ours later.
        for m in ANY_TOKEN_RE.finditer(text):
            if self._original(key_of(m)) is None:
                self._reserved.add(key_of(m)[:2])

        spans = self._wanted(text, self._split(text))
        names = [text[s.start : s.end] for s in spans if s.label == "KISI"]
        for s in spans:
            value = text[s.start : s.end]
            if s.label == "KISI" and self._people:
                # "Ahmet ... Ahmet Yılmaz": let the full name define the person.
                full = {fold(n): n for n in names if relation(value, n)}
                if len(full) == 1:
                    self._token("KISI", next(iter(full.values())))
            self._token(s.label, value, repeats=s.source != SOURCE)
        spans = self._add_repeats(text, spans)

        out, pos, length, ours = [], 0, 0, set()
        for s in spans:
            token = self._token(s.label, text[s.start : s.end], s.source != SOURCE)
            length += s.start - pos
            ours.add(length)
            length += len(token)
            out += [text[pos : s.start], token]
            pos = s.end
        masked = "".join([*out, text[pos:]])
        for m in TOKEN_AND_SUFFIX_RE.finditer(masked):
            if suffix := suffix_of(m):
                self._written.add((key_of(m), suffix))
        self._links.remember(masked, ours)
        return masked, spans

    def _wanted(self, text: str, pieces: Iterable[Span] = ()) -> list[Span]:
        return [
            s
            for s in resolve([*self._detect(text), *self._terms(text), *pieces], text)
            if (self._labels is None or s.label in self._labels)
            and text[s.start : s.end] not in self._allow
        ]

    def _token(self, label: str, value: str, repeats: bool = True) -> str:
        """repeats: mask the value wherever it comes back. Not for "123", a piece of a number."""
        if repeats:
            self._label_of.setdefault(value, label)
        known = self._token_of.get((label, value))
        if known is not None:
            return known
        link = self._people.link(value) if self._people and label == "KISI" else None
        if link:
            key = Key(label, *link)
        else:
            self._next[label] += 1
            while (label, self._next[label]) in self._reserved:
                self._next[label] += 1
            key = Key(label, self._next[label])
            if self._people and label == "KISI":
                self._people.add(key.number, value)
        token = str(key)
        m = TOKEN_RE.fullmatch(token)
        if m is None or key_of(m) != key:
            raise ValueError(f"label cannot be used in a placeholder: {label!r}")
        self._token_of[(label, value)] = token
        self._value_of[key] = value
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
        starts = [s.start for s in spans]  # in order, without overlaps
        for m in re.finditer(rf"(?<!\w)(?:{pattern})(?!\w)", text):
            i = bisect_right(starts, m.start())
            before_ends = i == 0 or spans[i - 1].end <= m.start()
            if before_ends and (i == len(spans) or m.end() <= starts[i]):
                found.append(Span(m.start(), m.end(), self._label_of[m.group()], 1.0, "vault"))
        return sorted(found, key=lambda s: s.start)

    @staticmethod
    def instructions(masked: str = "") -> str:
        """Text for the system prompt that tells the LLM how to treat placeholders.

        masked: the masked text the LLM will answer. If it says who wrote it ("ben [KISI_2]"), the
        instructions say so too; otherwise an LLM may greet somebody who is only mentioned.
        """
        writer = writer_of(masked)
        return f"{INSTRUCTIONS}\n- Mesajı yazan kişi {writer}." if writer else INSTRUCTIONS

    # ------------------------------------------------------------- restore

    def restore(self, text: str, *, escape: Callable[[str], str] | None = None) -> str:
        """Put the original values back. Unknown placeholders are left as they are, and so are
        those inside a link to a foreign site.

        escape: applied to every value put back, e.g. for text inside a JSON string.
        """
        return self._restore("", text, escape)

    def _restore(self, before: str, text: str, escape: Callable[[str], str] | None) -> str:
        """before: the end of the answer so far, with its placeholders."""
        whole = before + text
        blocked = {start for start, _ in self._links.blocked(whole)}

        def original(m: re.Match[str]) -> str:
            key, suffix = key_of(m), suffix_of(m)
            value = self._original(key)
            if value is None or m.start() in blocked:
                return m.group()
            shown = escape(value) if escape else value
            if suffix is None:
                return shown
            if self._fit_suffixes and (key, suffix) not in self._written:
                suffix = fit(suffix, value, key.label)
            return f"{shown}{m.string[m.start(7) - 1]}{suffix}"

        # Not sub() on the new text alone: whether "KISI_1" is a word of its own depends on what
        # stands before it.
        out: list[str] = []
        pos = len(before)
        for m in TOKEN_AND_SUFFIX_RE.finditer(whole, pos):
            start = m.start()
            first = whole.rfind("[", 0, pos)
            if out and not blocked & {first, start} and self._name_in_two(whole, first, pos, m):
                out.pop()  # the name is written once, by the second placeholder
                start = pos
            out += [whole[pos:start], original(m)]
            pos = m.end()
        return "".join([*out, whole[pos:]])

    def _name_in_two(self, text: str, start: int, end: int, m: re.Match[str]) -> bool:
        """Whether "[KISI_1_AD] [KISI_1_SOYAD]" ends here, for somebody known by one name only.

        start, end: the placeholder before this one.
        """
        key = key_of(m)
        person = self._people.get(key.number) if self._people and key.label == "KISI" else None
        if person is None or not person.single or key.form != "SOYAD" or m[0][0] != "[":
            return False
        if start < 0 or not re.fullmatch(r"\s{1,3}", text[end : m.start()]):
            return False
        first = TOKEN_RE.fullmatch(text, start, end)
        return first is not None and key_of(first) == Key("KISI", key.number, "AD")

    def _original(self, key: Key) -> str | None:
        if key in self._value_of:
            return self._value_of[key]
        person = self._people.get(key.number) if self._people and key.label == "KISI" else None
        return person.derive(key.form) if person else None

    def stream(self, *, escape: Callable[[str], str] | None = None) -> StreamRestorer:
        """A restorer for answers that arrive in pieces."""
        return StreamRestorer(self, escape=escape)

    def audit(self, text: str) -> AuditReport:
        """Check a raw LLM answer (before ``restore``) for personal data in plain text."""
        leaked: list[Span] = []
        new: list[Span] = []
        with self._lock:
            spans = self._add_repeats(text, self._wanted(text))
        for s in spans:
            (leaked if text[s.start : s.end] in self._label_of else new).append(s)
        return AuditReport(tuple(leaked), tuple(new))


class StreamRestorer:
    """Restore a streamed answer; a placeholder split between chunks is held until complete.

    stream = session.stream()
    for chunk in chunks:
        print(stream.feed(chunk), end="")
    print(stream.flush())
    """

    def __init__(self, session: Session, *, escape: Callable[[str], str] | None = None) -> None:
        self._session = session
        self._escape = escape
        self._buffer = ""
        self._before = ""  # the end of what was given out, before restoring

    def feed(self, chunk: str) -> str:
        self._buffer += chunk
        tail = OPEN_TAIL_RE.search(self._buffer)
        cut = tail.start() if tail else len(self._buffer)
        ready, self._buffer = self._buffer[:cut], self._buffer[cut:]
        return self._give(ready)

    def _give(self, text: str) -> str:
        out = self._session._restore(self._before, text, self._escape)
        self._before = open_link(self._before + text)
        return out

    def flush(self) -> str:
        """Return what is still held back. Call once, when the answer has ended."""
        rest, self._buffer = self._buffer, ""
        return self._give(rest)
