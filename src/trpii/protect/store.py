"""Sessions of many conversations at once, for servers. In memory only."""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable
from secrets import token_urlsafe
from threading import Lock

from trpii.protect.session import Session


class SessionStore:
    """Keeps sessions by id and forgets those that were not used for a while."""

    def __init__(
        self,
        new_session: Callable[[], Session],
        *,
        max_idle: float = 1800,
        max_sessions: int = 10_000,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._new_session = new_session
        self._max_idle = max_idle
        self._max_sessions = max_sessions
        self._clock = clock
        self._items: OrderedDict[str, tuple[float, Session]] = OrderedDict()  # oldest first
        self._lock = Lock()

    def __len__(self) -> int:
        with self._lock:
            self._expire()
            return len(self._items)

    def create(self, key: str | None = None) -> tuple[str, Session]:
        """A new session, under your own key or under an id nobody can guess."""
        key = key or token_urlsafe(24)
        session = self._new_session()
        with self._lock:
            self._items.pop(key, None)
            self._items[key] = (self._clock(), session)
            self._expire()
        return key, session

    def get(self, key: str) -> Session | None:
        with self._lock:
            self._expire()
            item = self._items.pop(key, None)
            if item is None:
                return None
            self._items[key] = (self._clock(), item[1])
            return item[1]

    def forget(self, key: str) -> bool:
        with self._lock:
            return self._items.pop(key, None) is not None

    def _expire(self) -> None:
        limit = self._clock() - self._max_idle
        while self._items:
            key, (used, _) = next(iter(self._items.items()))
            if used >= limit and len(self._items) <= self._max_sessions:
                break
            del self._items[key]
