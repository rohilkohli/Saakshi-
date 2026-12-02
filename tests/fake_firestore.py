"""A small in-memory stand-in for the parts of the Firestore client that saakshi.store uses.

Same shapes as google.cloud.firestore: client.collection(name).document(id).collection(name)..., document.get() / .set(),
collection.stream(), client.batch() with .set(ref, data), .update(ref, data, option=...) and .commit(), client.write_option(
last_update_time=...). Every write bumps the document's update_time, a commit is all or nothing, and an update whose precondition no
longer holds fails the whole commit with FailedPrecondition (named like the real exception, which the store recognises by name).
Faults can be injected.
"""
from __future__ import annotations

import threading
from typing import Any, Optional


class FailedPrecondition(Exception):
    pass


class NotFound(Exception):
    pass


class WriteResult:
    def __init__(self, update_time: int) -> None:
        self.update_time = update_time


class Option:
    def __init__(self, last_update_time: int) -> None:
        self.last_update_time = last_update_time


class Snap:
    def __init__(self, data: Optional[dict[str, Any]], update_time: Optional[int] = None, doc_id: str = "") -> None:
        self._d, self.update_time, self.id = data, update_time, doc_id

    @property
    def exists(self) -> bool:
        return self._d is not None

    def to_dict(self) -> Optional[dict[str, Any]]:
        return None if self._d is None else dict(self._d)


class DocRef:
    def __init__(self, db: "FakeFirestore", path: tuple[str, ...]) -> None:
        self.db, self.path = db, path

    def collection(self, name: str) -> "CollRef":
        return CollRef(self.db, self.path + (name,))

    def get(self) -> Snap:
        self.db.check_readable()
        return Snap(self.db.docs.get(self.path), self.db.times.get(self.path), self.path[-1])

    def set(self, data: dict[str, Any]) -> WriteResult:
        with self.db.lock:
            return self.db.apply(self.path, dict(data))

    def delete(self) -> None:
        with self.db.lock:
            self.db.docs.pop(self.path, None)
            self.db.times.pop(self.path, None)


class CollRef:
    def __init__(self, db: "FakeFirestore", path: tuple[str, ...]) -> None:
        self.db, self.path = db, path

    def document(self, doc_id: str) -> DocRef:
        return DocRef(self.db, self.path + (doc_id,))

    def stream(self) -> list[Snap]:
        self.db.check_readable()
        n = len(self.path)
        return [Snap(v, self.db.times.get(k), k[-1]) for k, v in sorted(self.db.docs.items()) if len(k) == n + 1 and k[:n] == self.path]


class Batch:
    def __init__(self, db: "FakeFirestore") -> None:
        self.db, self.ops = db, []

    def set(self, ref: DocRef, data: dict[str, Any]) -> None:
        self.ops.append(("set", ref.path, dict(data), None))

    def update(self, ref: DocRef, data: dict[str, Any], option: Optional[Option] = None) -> None:
        self.ops.append(("update", ref.path, dict(data), option))

    def commit(self) -> list[WriteResult]:
        self.db.commit_started.set()
        self.db.gate.wait()  # a test can hold commits here
        with self.db.lock:
            self.db.commit_attempts += 1
            if self.db.fail_commits > 0:
                self.db.fail_commits -= 1
                raise RuntimeError("injected commit failure")
            for kind, path, _, option in self.ops:  # nothing is applied unless every precondition holds
                if kind == "update":
                    if path not in self.db.docs:
                        raise NotFound(f"no document at {path}")
                    if option is not None and option.last_update_time != self.db.times.get(path):
                        raise FailedPrecondition("the stored version does not match the required base version")
            results = []
            for kind, path, data, _ in self.ops:
                results.append(self.db.apply(path, {**self.db.docs[path], **data} if kind == "update" else data))
            self.db.batches.append([op[1] for op in self.ops])
            if self.db.lose_ack > 0:  # the commit happened, but the caller never hears about it
                self.db.lose_ack -= 1
                raise TimeoutError("injected: the answer to a commit that went through was lost")
            return results


class FakeFirestore:
    def __init__(self) -> None:
        self.docs: dict[tuple[str, ...], dict[str, Any]] = {}
        self.times: dict[tuple[str, ...], int] = {}
        self.counter = 0
        self.batches: list[list[tuple[str, ...]]] = []  # the paths written by each successful commit, lease document first
        self.commit_attempts = 0
        self.fail_commits = 0
        self.lose_ack = 0
        self.unreadable = False
        self.lock = threading.Lock()
        self.gate = threading.Event()
        self.gate.set()
        self.commit_started = threading.Event()

    def apply(self, path: tuple[str, ...], data: dict[str, Any]) -> WriteResult:
        self.counter += 1
        self.docs[path], self.times[path] = data, self.counter
        return WriteResult(self.counter)

    def check_readable(self) -> None:
        if self.unreadable:
            raise PermissionError("injected: no access to the database")

    def collection(self, name: str) -> CollRef:
        return CollRef(self, (name,))

    def batch(self) -> Batch:
        return Batch(self)

    def write_option(self, last_update_time: int) -> Option:
        return Option(last_update_time)

    def documents_of(self, batch: list[tuple[str, ...]], kind: str) -> list[tuple[str, ...]]:
        """The audit or sales documents in one committed batch (leaving out the lease document)."""
        return [p for p in batch if len(p) > 2 and p[2] == kind]
