"""Append-only, hash-chained audit log. Each entry commits to the one before it,
so editing or deleting any past entry breaks verification from that point on."""
from __future__ import annotations

import hashlib
import json
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterable, Optional

GENESIS = "0" * 64


def canonical(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def entry_hash(prev_hash: str, body: dict[str, Any]) -> str:
    return hashlib.sha256((prev_hash + canonical(body)).encode("utf-8")).hexdigest()


def verify_entries(entries: Iterable[dict[str, Any]]) -> tuple[bool, Optional[int]]:
    """Recompute the chain. Returns (ok, index_of_first_bad_entry)."""
    prev = GENESIS
    for i, e in enumerate(entries):
        core = {k: v for k, v in e.items() if k not in ("hash", "prev_hash")}
        if e.get("prev_hash") != prev or e.get("hash") != entry_hash(prev, core):
            return False, i
        prev = e["hash"]
    return True, None


class AuditLog:
    def __init__(self, path: Optional[str | Path] = None, clock: Callable[[], float] = time.time) -> None:
        self._entries: list[dict[str, Any]] = []
        self._lock = threading.RLock()
        self._clock = clock
        self._path = Path(path) if path else None
        self._subs: list[Callable[[dict[str, Any]], None]] = []
        if self._path and self._path.exists():
            for line in self._path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self._entries.append(json.loads(line))

    def subscribe(self, fn: Callable[[dict[str, Any]], None]) -> None:
        self._subs.append(fn)

    def restore(self, entries: list[dict[str, Any]]) -> tuple[bool, Optional[int]]:
        """Install a chain read back from storage into an empty log, but only if it verifies and its sequence numbers run 1, 2, 3...
        Returns (ok, index_of_first_bad_entry); on failure nothing is installed."""
        ok, bad = verify_entries(entries)
        if ok:
            for i, e in enumerate(entries):
                if e.get("seq") != i + 1:
                    ok, bad = False, i
                    break
        if not ok:
            return False, bad
        with self._lock:
            if self._entries:
                raise RuntimeError("restore() needs an empty audit log")
            self._entries = [dict(e) for e in entries]
        return True, None

    @property
    def head(self) -> str:
        with self._lock:
            return self._entries[-1]["hash"] if self._entries else GENESIS

    def append(self, event: str, *, sale_id: Optional[str] = None, actor: str = "system",
               data: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        with self._lock:
            body = {
                "seq": len(self._entries) + 1,
                "ts": self._clock(),
                "event": event,
                "sale_id": sale_id,
                "actor": actor,
                "data": data or {},
            }
            prev = self.head
            entry = {**body, "prev_hash": prev, "hash": entry_hash(prev, body)}
            self._entries.append(entry)
            if self._path:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                with self._path.open("a", encoding="utf-8") as fh:
                    fh.write(canonical(entry) + "\n")
        for fn in list(self._subs):
            try:
                fn(entry)
            except Exception:  # a broken subscriber must never break the record
                pass
        return entry

    def entries(self, sale_id: Optional[str] = None) -> list[dict[str, Any]]:
        with self._lock:
            return [e for e in self._entries if sale_id is None or e["sale_id"] == sale_id]

    def verify(self) -> tuple[bool, Optional[int]]:
        with self._lock:
            return verify_entries(list(self._entries))

    def __len__(self) -> int:
        return len(self._entries)

    def __bool__(self) -> bool:  # an empty log is still a log; `x or default` must not discard it
        return True
