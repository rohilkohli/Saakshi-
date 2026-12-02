"""Durable storage for sales and the audit chain.

The engine never waits for storage. It hands over one *unit* per finished operation (the audit entries that operation wrote, plus
the state of every sale it changed). `FirestoreStore` queues units and a background thread writes them in batches, each batch
holding whole units, so what is stored always agrees with itself: a stored sale is never ahead of or behind the stored audit
entries that explain it. A crash can lose the last fraction of a second of units; it cannot leave half of one. The hash chain
shows any other gap (a missing or edited entry) when it is verified on restore.

Firestore documents hold one JSON string per record. That keeps Decimals exact (they are text in the sale state) and avoids
Firestore's nesting and number-type limits.

Only one process may write a namespace. Cloud Run can run an old and a new instance side by side for a while, and two writers would
fork the chain. Each FirestoreStore claims a lease document when it starts, and every batch it writes carries a precondition on that
document, so once a newer process has claimed it, the older one's writes are refused by Firestore itself, atomically. The older one then
marks itself `fenced`, stops writing and tells its owner (`on_fenced`).
"""
from __future__ import annotations

import json
import logging
import queue
import threading
import time
import uuid
from typing import Any, Callable, Optional, Protocol

log = logging.getLogger("saakshi.store")


def _dump(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


class Store(Protocol):
    kind: str
    namespace: str  # the namespace a newly built engine should use
    fenced: bool  # True once a newer process has taken over writing this namespace: nothing more can be recorded here

    def save_unit(self, namespace: str, audit: list[dict[str, Any]], sales: dict[str, dict[str, Any]]) -> None: ...
    def save_usage(self, day: str, seconds: float) -> None: ...
    def load_usage(self, day: str) -> float: ...
    def save_session(self, namespace: str, summary: dict[str, Any]) -> None: ...
    def load_sessions(self, namespace: Optional[str] = None, limit: int = 50) -> list[dict[str, Any]]: ...
    def load(self, namespace: Optional[str] = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]: ...
    def new_namespace(self, name: Optional[str] = None) -> str: ...
    def flush(self, timeout: float = 10.0) -> bool: ...
    def close(self) -> None: ...
    def stats(self) -> dict[str, Any]: ...


def _next_name(current: str, name: Optional[str]) -> str:
    return name or f"{current.split('@')[0]}@{int(time.time() * 1000)}"


class MemoryStore:
    """Dict-backed stand-in with the same contract. It survives building a new engine, not a process restart: for tests and demos."""

    kind = "memory"
    fenced = False

    def __init__(self, namespace: str = "default") -> None:
        self.namespace = namespace
        self._ns: dict[str, tuple[dict[int, str], dict[str, str]]] = {}
        self._usage: dict[str, float] = {}
        self._sessions: dict[str, list[str]] = {}
        self._lock = threading.Lock()
        self.units = 0

    def _bucket(self, ns: str) -> tuple[dict[int, str], dict[str, str]]:
        return self._ns.setdefault(ns, ({}, {}))

    def save_unit(self, namespace: str, audit: list[dict[str, Any]], sales: dict[str, dict[str, Any]]) -> None:
        with self._lock:
            a, s = self._bucket(namespace)
            for e in audit:
                a[int(e["seq"])] = _dump(e)  # a JSON round trip: anything unserialisable fails here, in tests, not in production
            for sid, state in sales.items():
                s[sid] = _dump(state)
            self.units += 1

    def save_usage(self, day: str, seconds: float) -> None:
        with self._lock:
            self._usage[day] = float(seconds)

    def load_usage(self, day: str) -> float:
        with self._lock:
            return self._usage.get(day, 0.0)

    def save_session(self, namespace: str, summary: dict[str, Any]) -> None:
        with self._lock:
            self._sessions.setdefault(namespace, []).append(_dump(summary))

    def load_sessions(self, namespace: Optional[str] = None, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            return [json.loads(x) for x in self._sessions.get(namespace or self.namespace, [])][-limit:]

    def load(self, namespace: Optional[str] = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        with self._lock:
            a, s = self._bucket(namespace or self.namespace)
            return [json.loads(s[k]) for k in sorted(s)], [json.loads(a[k]) for k in sorted(a)]

    def new_namespace(self, name: Optional[str] = None) -> str:
        self.namespace = _next_name(self.namespace, name)
        return self.namespace

    def flush(self, timeout: float = 10.0) -> bool:
        return True

    def close(self) -> None:
        pass

    def stats(self) -> dict[str, Any]:
        return {"kind": self.kind, "namespace": self.namespace, "queued": 0, "write_errors": 0, "dropped": 0, "last_error": None,
                "fenced": self.fenced}


class FirestoreStore:
    """Layout:  saakshi/{namespace}/audit/{seq:08d},  saakshi/{namespace}/sales/{sale_id},  saakshi/_usage_{YYYY-MM-DD},
    saakshi/_current (which namespace to restore), saakshi/_writer_{namespace} (the lease). `client` is injectable so tests can use
    a fake; the real one needs the google-cloud-firestore package and the role roles/datastore.user on the service account."""

    kind = "firestore"
    ROOT = "saakshi"

    def __init__(self, namespace: Optional[str] = None, *, client: Any = None, project: Optional[str] = None,
                 database: Optional[str] = None, flush_interval_s: float = 0.2, max_writes: int = 400,
                 max_queue: int = 20000, default_namespace: str = "default",
                 on_fenced: Optional[Callable[[], None]] = None) -> None:
        if client is None:
            from google.cloud import firestore  # imported here so nothing else in the app needs the package
            client = firestore.Client(project=project, database=database)
        self._db = client
        self._me = uuid.uuid4().hex
        self.fenced = False
        self.on_fenced = on_fenced  # called once, from the writer thread, when another process takes over
        self.namespace = namespace or self._read_pointer() or default_namespace
        self._claim()
        self._flush_interval_s, self._max_writes = flush_interval_s, max_writes
        self._q: queue.Queue = queue.Queue(maxsize=max_queue)
        self._cv = threading.Condition()
        self._pending = 0  # items queued or being written
        self._stop, self._abort = threading.Event(), threading.Event()
        self.write_errors = 0
        self.dropped = 0
        self.last_error: Optional[str] = None
        self._thread = threading.Thread(target=self._run, name="saakshi-store-writer", daemon=True)
        self._thread.start()

    # ------------------------------------------------------------------ references
    def _doc(self, *path: str) -> Any:
        ref: Any = self._db.collection(self.ROOT)
        for i, part in enumerate(path):
            ref = ref.document(part) if i % 2 == 0 else ref.collection(part)
        return ref

    def _read_pointer(self) -> Optional[str]:
        snap = self._db.collection(self.ROOT).document("_current").get()  # raises on no access: starting blind could overwrite history
        return (snap.to_dict() or {}).get("namespace") if snap.exists else None

    def _lease_ref(self, namespace: str) -> Any:
        return self._db.collection(self.ROOT).document(f"_writer_{namespace}")

    def _claim(self) -> None:
        """Become the one writer of the current namespace. Whoever held it before is refused from its next write on."""
        self._lease_time = self._lease_ref(self.namespace).set({"owner": self._me, "claimed": time.time()}).update_time

    # ------------------------------------------------------------------ writes: they only enqueue
    def _enqueue(self, item: tuple, weight: int) -> None:
        with self._cv:
            self._pending += 1
        try:
            self._q.put_nowait(item)
        except queue.Full:
            with self._cv:
                self._pending -= 1
                self.dropped += weight
                self._cv.notify_all()
            log.error("store queue is full; %d record(s) dropped (the audit chain will show the gap)", weight)

    def save_unit(self, namespace: str, audit: list[dict[str, Any]], sales: dict[str, dict[str, Any]]) -> None:
        if not (audit or sales):
            return
        if self.fenced:
            self.dropped += len(audit) + len(sales)
            return
        self._enqueue(("unit", namespace, list(audit), dict(sales)), len(audit) + len(sales))

    def save_usage(self, day: str, seconds: float) -> None:
        if self.fenced:
            self.dropped += 1
            return
        self._enqueue(("usage", day, float(seconds)), 1)

    def save_session(self, namespace: str, summary: dict[str, Any]) -> None:
        """A finished voice session's measurements (latencies, turns, cost estimate): evaluation data worth keeping."""
        if self.fenced:
            self.dropped += 1
            return
        self._enqueue(("session", namespace, summary), 1)

    def new_namespace(self, name: Optional[str] = None) -> str:
        if self.fenced:
            raise RuntimeError("This instance was replaced by a newer one and can no longer write.")
        self.flush()
        self.namespace = _next_name(self.namespace, name)
        self._claim()
        self._db.collection(self.ROOT).document("_current").set({"namespace": self.namespace, "updated": time.time()})
        return self.namespace

    # ------------------------------------------------------------------ the writer thread
    @staticmethod
    def _weight(item: tuple) -> int:
        return len(item[2]) + len(item[3]) if item[0] == "unit" else 1  # sessions and usage are single documents

    def _commit(self, batch_items: list[tuple]) -> None:
        audits: list[tuple[str, dict[str, Any]]] = []
        sales: dict[tuple[str, str], dict[str, Any]] = {}  # many updates of one sale collapse into the latest
        usage: dict[str, float] = {}
        sessions: list[tuple[str, dict[str, Any]]] = []
        for item in batch_items:
            if item[0] == "session":
                if item[1] != self.namespace:
                    self.dropped += 1
                else:
                    sessions.append((item[1], item[2]))
            elif item[0] == "unit":
                _, ns, audit, sale_states = item
                if ns != self.namespace:  # a straggler from an engine that a reset replaced: its chain is closed
                    self.dropped += len(audit) + len(sale_states)
                    continue
                audits += [(ns, e) for e in audit]
                for sid, state in sale_states.items():
                    sales[(ns, sid)] = state
            else:
                usage[item[1]] = item[2]
        if not (audits or sales or usage or sessions):
            return
        now = time.time()
        wb = self._db.batch()
        # The first write is the lease: it only succeeds while nobody else has claimed the namespace since our last commit.
        wb.update(self._lease_ref(self.namespace), {"heartbeat": now}, option=self._db.write_option(last_update_time=self._lease_time))
        for ns, e in audits:
            wb.set(self._doc(ns, "audit", f"{int(e['seq']):08d}"),
                   {"json": _dump(e), "seq": int(e["seq"]), "event": e["event"], "sale_id": e.get("sale_id")})
        for (ns, sid), state in sales.items():
            wb.set(self._doc(ns, "sales", sid), {"json": _dump(state), "sale_id": sid, "state": state.get("state"), "updated": now})
        for day, seconds in usage.items():
            wb.set(self._doc(f"_usage_{day}"), {"day": day, "seconds": seconds, "updated": now})
        for ns, summary in sessions:
            wb.set(self._doc(ns, "sessions", f"{int(float(summary.get('ended_at') or now) * 1000):015d}"), {"json": _dump(summary), "updated": now})
        results = wb.commit()  # one atomic write: the units in it land together or not at all, and only while the lease is ours
        self._lease_time = results[0].update_time

    def _run(self) -> None:
        backoff = 0.5
        while True:
            try:
                first = self._q.get(timeout=self._flush_interval_s)
            except queue.Empty:
                if self._stop.is_set():
                    return
                continue
            items, weight = [first], self._weight(first)
            while weight < self._max_writes:
                try:
                    nxt = self._q.get_nowait()
                except queue.Empty:
                    break
                items.append(nxt)
                weight += self._weight(nxt)
            if self.fenced:
                self.dropped += weight
            while not self.fenced:
                try:
                    self._commit(items)
                    backoff = 0.5
                    break
                except Exception as exc:  # noqa: BLE001 - keep the records and try again; the queue holds the rest meanwhile
                    if self._rival_has_the_lease(exc):
                        self.dropped += weight
                        self._fence()
                        break
                    self.write_errors += 1
                    self.last_error = f"{type(exc).__name__}: {str(exc)[:200]}"
                    log.error("store write failed (%s); retrying in %.1fs, %d record(s) waiting", self.last_error, backoff, weight)
                    if self._abort.wait(backoff):  # closing and out of time: give up on this batch
                        self.dropped += weight
                        break
                    backoff = min(backoff * 2, 10.0)
            with self._cv:
                self._pending -= len(items)
                self._cv.notify_all()

    def _rival_has_the_lease(self, exc: Exception) -> bool:
        """Firestore refused our batch because the lease document changed. Usually that is another process claiming it. It can also be
        our own earlier commit, which went through after we gave up waiting for the answer, so look at who the owner is."""
        if type(exc).__name__ != "FailedPrecondition":
            return False
        try:
            snap = self._lease_ref(self.namespace).get()
        except Exception:  # noqa: BLE001 - cannot tell: treat it as a transient failure and try again
            return False
        owner = (snap.to_dict() or {}).get("owner") if snap.exists else None
        if owner == self._me:
            self._lease_time = snap.update_time
            return False
        return True

    def _fence(self) -> None:
        if self.fenced:
            return
        self.fenced = True
        self.last_error = "replaced by a newer instance"
        log.error("Another process has taken over writing %r. This instance will not store anything more.", self.namespace)
        if self.on_fenced is not None:
            try:
                self.on_fenced()
            except Exception:  # noqa: BLE001
                log.exception("on_fenced callback failed")

    # ------------------------------------------------------------------ lifecycle
    def flush(self, timeout: float = 10.0) -> bool:
        """Wait until everything queued so far has been written. True if it all went out within the timeout."""
        deadline = time.monotonic() + timeout
        with self._cv:
            while self._pending > 0:
                left = deadline - time.monotonic()
                if left <= 0:
                    return False
                self._cv.wait(left)
            return True

    def close(self, timeout: float = 8.0) -> None:
        ok = self.flush(timeout)
        if not ok:
            self._abort.set()
            log.error("store closed with records still unwritten")
        self._stop.set()
        self._thread.join(timeout=2.0)

    def stats(self) -> dict[str, Any]:
        with self._cv:
            queued = self._pending
        return {"kind": self.kind, "namespace": self.namespace, "queued": queued, "write_errors": self.write_errors,
                "dropped": self.dropped, "last_error": self.last_error, "fenced": self.fenced}

    # ------------------------------------------------------------------ reads
    def load(self, namespace: Optional[str] = None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        ns = namespace or self.namespace
        audit = [json.loads(d.to_dict()["json"]) for d in self._doc(ns, "audit").stream()]
        sales = [json.loads(d.to_dict()["json"]) for d in self._doc(ns, "sales").stream()]
        audit.sort(key=lambda e: e["seq"])
        sales.sort(key=lambda s: (s.get("created_at", 0), s["sale_id"]))
        return sales, audit

    def load_sessions(self, namespace: Optional[str] = None, limit: int = 50) -> list[dict[str, Any]]:
        docs = sorted((d.id, d.to_dict()["json"]) for d in self._doc(namespace or self.namespace, "sessions").stream())  # ids are end times
        return [json.loads(j) for _, j in docs][-limit:]

    def load_usage(self, day: str) -> float:
        snap = self._doc(f"_usage_{day}").get()
        return float((snap.to_dict() or {}).get("seconds", 0.0)) if snap.exists else 0.0


def make_store(kind: Optional[str], namespace: Optional[str] = None, project: Optional[str] = None,
               database: Optional[str] = None) -> Optional[Store]:
    k = (kind or "").strip().lower()
    if k in ("", "none", "off"):
        return None
    if k == "memory":
        return MemoryStore(namespace or "default")
    if k == "firestore":
        return FirestoreStore(namespace, project=project, database=database)
    raise ValueError(f"Unknown SAAKSHI_STORE {kind!r}: use 'firestore', 'memory', or leave it unset.")
