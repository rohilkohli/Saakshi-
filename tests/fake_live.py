"""Test doubles for the Live API (message builders and sessions live in saakshi.fake_live)."""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Optional

from saakshi.fake_live import (FakeLiveSession, audio_msg, cancel_msg, go_away_msg, input_tx_msg, interrupted_msg,  # noqa: F401
                               output_tx_msg, resumption_msg, tool_call_msg, turn_complete_msg, usage_msg)


class ApiError(Exception):
    def __init__(self, code: int, msg: str = "") -> None:
        super().__init__(f"{code} {msg}")
        self.code = code


class FakeFactory:
    """session_factory(level, handle) -> async context manager. Records how it was called."""

    def __init__(self, sessions: Optional[list[FakeLiveSession]] = None, reject: Optional[dict[int, Exception]] = None) -> None:
        self.sessions = sessions or [FakeLiveSession()]
        self.reject = reject or {}
        self.calls: list[tuple[int, Optional[str]]] = []
        self._i = 0
        self.closed = 0

    def __call__(self, level: int, handle: Optional[str]):
        self.calls.append((level, handle))
        if level in self.reject:
            exc = self.reject[level]

            @asynccontextmanager
            async def bad():
                raise exc
                yield  # pragma: no cover

            return bad()
        session = self.sessions[min(self._i, len(self.sessions) - 1)]
        self._i += 1
        factory = self

        @asynccontextmanager
        async def ok():
            try:
                yield session
            finally:
                factory.closed += 1

        return ok()
