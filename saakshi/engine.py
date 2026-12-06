"""The sale engine: the single source of truth for every sale.

The voice model never holds state and never does arithmetic. It asks this engine, and says
only what the engine's result tells it. Every operation is idempotent where a repeat is
plausible (barge-in can cancel a tool call and the model may retry), every change is written
to a hash-chained audit log, and a sale commits only through one gate (`_commit`).

Closed loop (the safe protocol):
    propose -> read-back -> seller confirms -> operator confirms -> commit
    (a rule flag after both confirm -> supervisor approval -> commit)
Open loop (the baseline for the paired comparison):
    propose -> commit as soon as the draft is clean (flags still go to a supervisor)
"""
from __future__ import annotations

import logging
import math
import re
import secrets
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Callable, Iterable, Optional

from . import approval_challenge as ac
from .audit import AuditLog
from .config import Settings
from .fmt import dstr, inr, money
from .metrics import summarize
from .models import (
    Approval, Confirmation, EngineResult, Party, Protocol, Receipt,
    Sale, SaleState, SaleValues, VersionRecord, sale_from_state, sale_to_state,
)
from .readback import build_readback
from .rules import evaluate_flags, moisture_cut
from .store import Store

log = logging.getLogger("saakshi.engine")
IST = timezone(timedelta(hours=5, minutes=30))
_ACTIVE = (SaleState.DRAFT, SaleState.AWAITING_CONFIRMATION)
_MAX_NUMBER = Decimal("1000000000")
_WS = re.compile(r"\s+")
_CTRL = re.compile(r"[\x00-\x1f\x7f]")


# --------------------------------------------------------------------------- input parsing
class InputError(ValueError):
    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field


def to_decimal(value: Any, field: str, *, allow_zero: bool = False) -> Decimal:
    """Parse a spoken/typed number exactly. Floats go through repr so 52.4 stays 52.4."""
    if value is None or isinstance(value, bool):
        raise InputError(field, f"{field} must be a number")
    try:
        if isinstance(value, Decimal):
            d = value
        elif isinstance(value, int):
            d = Decimal(value)
        elif isinstance(value, float):
            if not math.isfinite(value):
                raise InputError(field, f"{field} must be a finite number")
            d = Decimal(repr(value))
        elif isinstance(value, str):
            d = Decimal(value.strip().replace(",", "").replace("₹", "").replace("%", "").strip())
        else:
            raise InputError(field, f"{field} must be a number")
    except InvalidOperation:
        raise InputError(field, f"{field} is not a valid number") from None
    if not d.is_finite():
        raise InputError(field, f"{field} must be a finite number")
    if d < 0 or (d == 0 and not allow_zero):
        raise InputError(field, f"{field} must be greater than zero")
    if d > _MAX_NUMBER:
        raise InputError(field, f"{field} is unreasonably large; check the digits")
    if d.as_tuple().exponent < -3:  # type: ignore[operator]
        d = d.quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
    return d


def clean_name(value: Any) -> str:
    if not isinstance(value, str):
        raise InputError("seller_name", "seller_name must be text")
    name = _WS.sub(" ", _CTRL.sub(" ", value)).strip()
    if not name:
        raise InputError("seller_name", "seller_name is empty")
    if len(name) > 80:
        raise InputError("seller_name", "seller_name is too long (80 characters maximum)")
    return name


def resolve_weight(total_kg: Any, tonnes: Any, quintals: Any, extra_kg: Any) -> Optional[Decimal]:
    """Total kilograms from whatever was spoken. Returns None when no weight was given at all."""
    parts = {"tonnes": tonnes, "quintals": quintals, "extra_kg": extra_kg}
    given = {k: v for k, v in parts.items() if v is not None}
    if total_kg is not None and given:
        raise InputError("weight", "give either total_kg, or tonnes/quintals/extra_kg, not both")
    if total_kg is not None:
        return to_decimal(total_kg, "total_kg")
    if not given:
        return None
    total = Decimal(0)
    mult = {"tonnes": Decimal(1000), "quintals": Decimal(100), "extra_kg": Decimal(1)}
    for k, v in given.items():
        total += to_decimal(v, k, allow_zero=True) * mult[k]
    if total <= 0:
        raise InputError("weight", "weight must be greater than zero")
    return total


# --------------------------------------------------------------------------- unit of work
@dataclass
class _Challenge:
    """An open typed confirmation: one per approval, in memory only (a restart simply asks the supervisor again)."""
    approval_id: str
    action: str
    approver: str
    version: int
    code: str
    expires_at: float
    tries_left: int
    note: str
    source: str


class _UnitLock:
    """A re-entrant lock that also marks a unit of work. When the outermost `with` block ends, `on_done` runs once, still holding
    the lock, so everything one operation changed is handed to the store in one piece."""

    def __init__(self, on_done: Callable[[], None]) -> None:
        self._lock = threading.RLock()
        self._depth = 0
        self._owner: Optional[int] = None
        self._on_done = on_done

    def __enter__(self) -> "_UnitLock":
        self._lock.acquire()
        if self._depth == 0:
            self._owner = threading.get_ident()
        self._depth += 1
        return self

    def __exit__(self, *exc: Any) -> None:
        self._depth -= 1
        try:
            if self._depth == 0:
                self._owner = None
                try:
                    self._on_done()
                except Exception:  # noqa: BLE001 - storage trouble must never break a sale operation
                    log.exception("could not hand an operation to the store")
        finally:
            self._lock.release()

    def held_by_me(self) -> bool:
        return self._owner == threading.get_ident()


# --------------------------------------------------------------------------- engine
class SaleEngine:
    def __init__(
        self,
        settings: Optional[Settings] = None,
        *,
        protocol: Protocol | str = Protocol.CLOSED_LOOP,
        clock: Optional[Callable[[], float]] = None,
        audit: Optional[AuditLog] = None,
        operator_id: str = "operator",
        store: Optional[Store] = None,
        namespace: Optional[str] = None,
        challenge_ttl_s: float = 120.0,
        public_url: Optional[str] = None,
    ) -> None:
        self.settings = settings or Settings()
        self.protocol = Protocol(protocol)
        self._clock = clock or time.time
        self.audit = audit if audit is not None else AuditLog(clock=self._clock)  # an empty log is falsy: never use `or`
        self.operator_id = operator_id
        self.public_url = public_url.rstrip("/") if public_url else None
        self._store = store
        self._ns = namespace or (store.namespace if store is not None else "")  # fixed now: a reset moves new engines, never this one
        self._unit_audit: list[dict[str, Any]] = []  # audit entries written during the current operation
        self._unit_dirty: dict[str, Sale] = {}  # sales that operation changed
        self._lock = _UnitLock(self._unit_done)
        self._sales: dict[str, Sale] = {}
        self._order: list[str] = []
        self._approvals: dict[str, str] = {}  # approval_id -> sale_id
        self._challenge_ttl_s = float(challenge_ttl_s)
        self._challenges: dict[str, _Challenge] = {}  # approval_id -> the open typed confirmation, if any
        self._challenge_refusals: dict[str, int] = {}  # approval_id -> refusals already written to the audit log
        self._challenge_issued: dict[str, int] = {}  # approval_id -> codes issued so far (capped)
        self._seq = 0
        self._scale_kg: Optional[Decimal] = None
        self._subs: list[Callable[[dict[str, Any]], None]] = []
        if store is not None:
            self.audit.subscribe(self._on_audit)

    # ------------------------------------------------------------------ storage
    def _on_audit(self, entry: dict[str, Any]) -> None:
        if self._lock.held_by_me():  # inside an operation: it goes out together with the sale state it explains
            self._unit_audit.append(entry)
        else:  # written from outside (the tool dispatcher's call and result lines): its own unit
            self._store.save_unit(self._ns, [entry], {})  # type: ignore[union-attr]

    def _persist(self, sale: Sale) -> None:
        if self._store is not None:
            self._unit_dirty[sale.sale_id] = sale

    @property
    def namespace(self) -> str:
        return self._ns

    REPLACED = ("This server instance was replaced by a newer one, so it can no longer record anything. "
                "Tell the operator that nothing was saved or changed, and ask them to reload the page.")

    @property
    def replaced(self) -> bool:
        """True once another process has taken over the stored record. Nothing done here would be kept, so nothing is allowed."""
        return self._store is not None and bool(getattr(self._store, "fenced", False))

    def _blocked(self) -> Optional[EngineResult]:
        return self._res("unavailable", self.REPLACED, next_step="reload_page") if self.replaced else None

    def _unit_done(self) -> None:
        if self._store is None or not (self._unit_audit or self._unit_dirty):
            return
        audit, dirty = self._unit_audit, self._unit_dirty
        self._unit_audit, self._unit_dirty = [], {}
        self._store.save_unit(self._ns, audit, {sid: sale_to_state(s) for sid, s in dirty.items()})

    def restore_from_store(self) -> dict[str, Any]:
        """Rebuild the engine from what the store holds. Nothing is installed unless the audit chain verifies. Sales that were still
        open (their voice session ended with the old process) are cancelled and the cancellation is audited. Returns a report."""
        report: dict[str, Any] = {"status": "disabled", "namespace": self._ns}
        if self._store is None:
            return report
        sales_states, entries = self._store.load(self._ns)
        report.update(status="empty", sales=0, audit_entries=len(entries), chain_ok=True, first_bad_index=None,
                      closed_open_sales=[], receipt_mismatches=[], unreadable_sales=[])
        if not entries and not sales_states:
            return report
        with self._lock:
            if self._sales or len(self.audit):
                raise RuntimeError("restore_from_store() needs a fresh engine")
            ok, bad = self.audit.restore(entries) if entries else (False, None)  # sales without any audit trail are not trusted
            if not ok:
                report.update(status="chain_broken", chain_ok=False, first_bad_index=bad)
                return report
            for state in sorted(sales_states, key=lambda x: (x.get("created_at", 0), x.get("sale_id", ""))):
                try:
                    sale = sale_from_state(state)
                except Exception:  # noqa: BLE001 - one unreadable record must not hide the rest
                    report["unreadable_sales"].append(state.get("sale_id"))
                    log.exception("could not read stored sale %s", state.get("sale_id"))
                    continue
                self._sales[sale.sale_id] = sale
                self._order.append(sale.sale_id)
                if sale.approval is not None:
                    self._approvals[sale.approval.approval_id] = sale.sale_id
                tail = sale.sale_id.rsplit("-", 1)[-1]
                if tail.isdigit():
                    self._seq = max(self._seq, int(tail))
            for e in reversed(entries):
                if e["event"] == "scale_reading":
                    raw = (e.get("data") or {}).get("scale_kg")
                    self._scale_kg = Decimal(raw) if raw is not None else None
                    break
            hashes = {e["sale_id"]: e["hash"][:10] for e in entries if e["event"] == "receipt_committed" and e.get("sale_id")}
            for sale in self._sales.values():
                if sale.receipt is not None and hashes.get(sale.sale_id) != sale.receipt.verify_code:
                    report["receipt_mismatches"].append(sale.sale_id)
            now = self._clock()
            for sale in list(self._sales.values()):
                if sale.state in _ACTIVE:
                    sale.state = SaleState.CANCELLED
                    sale.terminal_at = now
                    sale.terminal_note = "Closed when the server restarted: the voice session that opened this sale ended."
                    self.audit.append("sale_cancelled", sale_id=sale.sale_id, actor="system", data={"reason": "server_restart"})
                    self._persist(sale)
                    report["closed_open_sales"].append(sale.sale_id)
            report.update(sales=len(self._sales),
                          status="inconsistent" if report["receipt_mismatches"] or report["unreadable_sales"] else "restored")
        return report

    # ------------------------------------------------------------------ environment inputs
    def now(self) -> float:
        return self._clock()

    def set_scale_reading(self, kg: Any) -> None:
        """The weighbridge feed (or the demo UI) sets this; the voice model never does."""
        if self.replaced:
            raise InputError("scale", self.REPLACED)
        with self._lock:
            self._scale_kg = None if kg is None else to_decimal(kg, "scale_kg")
            self.audit.append("scale_reading", actor="scale", data={"scale_kg": dstr(self._scale_kg)})

    @property
    def scale_kg(self) -> Optional[Decimal]:
        return self._scale_kg

    def subscribe(self, fn: Callable[[dict[str, Any]], None]) -> None:
        self._subs.append(fn)

    def _notify(self, sale: Sale) -> None:
        self._persist(sale)  # every change to a sale ends in a notification, so this is the one place that stores it
        event = {"type": "sale_updated", "sale": self._snapshot(sale)}
        for fn in list(self._subs):
            try:
                fn(event)
            except Exception:
                pass

    # ------------------------------------------------------------------ lookups
    def _find(self, sale_id: Optional[str], default_states: tuple[SaleState, ...]) -> Optional[Sale]:
        if sale_id:
            return self._sales.get(str(sale_id).strip().upper())
        for sid in reversed(self._order):
            if self._sales[sid].state in default_states:
                return self._sales[sid]
        return None

    def _latest(self) -> Optional[Sale]:
        return self._sales[self._order[-1]] if self._order else None

    def _snapshot(self, sale: Sale) -> dict[str, Any]:
        rb = build_readback(sale, self.settings) if sale.state is SaleState.AWAITING_CONFIRMATION else None
        d = sale.to_dict(self._clock(), readback=rb)
        rule = self.settings.rule_for(sale.values.crop)
        if rule is not None:  # what the reference rate would have paid, so a below-reference sale shows its gap in rupees
            at_ref = money(sale.values.total_kg / Decimal(100) * rule.reference_rate)
            gap = at_ref - sale.amount
            cut = moisture_cut(sale.values, rule)
            d["reference"] = {
                "rate": dstr(rule.reference_rate), "rate_display": f"{inr(rule.reference_rate)} per quintal", "season": rule.season,
                "verified": rule.verified, "moisture_limit": dstr(rule.moisture_limit),
                "amount_at_reference": dstr(at_ref), "amount_at_reference_display": inr(at_ref),
                "gap_inr": dstr(gap) if gap > 0 else "0", "gap_display": inr(gap) if gap > 0 else None,
                # where the rate and the moisture rule came from, so the receipt can print it
                "source": rule.rate_source, "notified_on": rule.notified_on, "effective_from": rule.effective_from,
                "moisture_reject": None if rule.moisture_reject is None else dstr(rule.moisture_reject),
                "moisture_band": rule.moisture_band(sale.values.moisture_pct), "moisture_verified": rule.moisture_verified,
                "moisture_source": rule.moisture_source,
                "moisture_cut_pct": dstr(cut[0]) if cut else None,
                "moisture_cut_per_quintal_display": inr(cut[1]) if cut else None,
                "moisture_cut_on_sale": dstr(cut[2]) if cut else None, "moisture_cut_on_sale_display": inr(cut[2]) if cut else None,
            }
        return d

    def _res(self, status: str, message: str, sale: Optional[Sale] = None, *, next_step: str = "",
             retryable: bool = False, extra: Optional[dict[str, Any]] = None,
             with_readback: bool = False) -> EngineResult:
        r = EngineResult(status=status, message=message, retryable=retryable, next_step=next_step,
                         sale=sale, extra=extra or {})
        if sale is not None:
            r.sale_dict = self._snapshot(sale)
            if with_readback and sale.state is SaleState.AWAITING_CONFIRMATION:
                r.readback = build_readback(sale, self.settings)
        return r

    def get_sale(self, sale_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            s = self._sales.get(sale_id.strip().upper())
            return self._snapshot(s) if s else None

    def sales(self, states: Optional[Iterable[SaleState]] = None) -> list[dict[str, Any]]:
        with self._lock:
            wanted = set(states) if states else None
            return [self._snapshot(self._sales[i]) for i in self._order
                    if wanted is None or self._sales[i].state in wanted]

    def sale_objects(self) -> list[Sale]:
        with self._lock:
            return [self._sales[i] for i in self._order]

    def pending_approvals(self) -> list[dict[str, Any]]:
        with self._lock:
            out = []
            for sid in self._order:
                s = self._sales[sid]
                if s.state is SaleState.PENDING_APPROVAL and s.approval and s.approval.status == "pending":
                    out.append({"approval": s.approval.to_dict(), "sale": self._snapshot(s)})
            return out

    def summary(self) -> dict[str, Any]:
        with self._lock:
            return summarize(self.sale_objects(), self._clock())

    # ------------------------------------------------------------------ propose
    def propose(self, *, seller_name: Any = None, crop: Any = None, moisture_pct: Any = None,
                rate_per_quintal: Any = None, total_kg: Any = None, tonnes: Any = None,
                quintals: Any = None, extra_kg: Any = None, actor: str = "agent") -> EngineResult:
        if (blocked := self._blocked()) is not None:
            return blocked
        with self._lock:
            try:
                parsed, missing = self._parse(seller_name, crop, moisture_pct, rate_per_quintal,
                                              total_kg, tonnes, quintals, extra_kg)
            except InputError as e:
                self.audit.append("proposal_rejected", actor=actor, data={"field": e.field, "reason": str(e)})
                return self._res("invalid_value", f"{e} Ask the operator to repeat that value, then call propose_receipt again.",
                                 next_step="ask_operator_to_repeat", retryable=True, extra={"field": e.field})
            if missing:
                return self._res("missing_fields",
                                 "Missing: " + ", ".join(missing) + ". Ask the operator for these, then call propose_receipt once with everything.",
                                 next_step="ask_operator_for_missing", retryable=True, extra={"missing": missing})
            values = parsed
            assert values is not None
            latest = self._latest()
            if (latest is not None and latest.state in (SaleState.COMMITTED, SaleState.PENDING_APPROVAL)
                    and latest.values.same_as(values)
                    and self._clock() - latest.created_at <= self.settings.dedupe_window_s):
                return self._same_again(latest)  # a retry after an interrupted call, not a second truck
            active = self._find(None, _ACTIVE)
            if active is not None:
                if active.values.same_as(values):
                    return self._same_again(active)
                return self._res(
                    "sale_in_progress",
                    f"Sale {active.sale_id} is still open (state: {active.state.value}). To change it call correct_receipt; "
                    "to drop it call cancel_receipt. Do not start a second sale.",
                    active, next_step="correct_or_cancel", retryable=False, with_readback=True)
            self._seq += 1
            sale_id = f"{self.settings.id_prefix}-{self._seq:04d}"
            now = self._clock()
            sale = Sale(sale_id=sale_id, operator_id=self.operator_id, protocol=self.protocol, created_at=now,
                        state=SaleState.DRAFT, version=1, values=values, scale_kg=self._scale_kg,
                        flags=evaluate_flags(values, self._scale_kg, self.settings))
            sale.history.append(VersionRecord(1, values, list(sale.flags), now, "proposed"))
            self._sales[sale_id] = sale
            self._order.append(sale_id)
            self.audit.append("sale_proposed", sale_id=sale_id, actor=actor, data={
                "version": 1, "values": values.to_dict(), "scale_kg": dstr(self._scale_kg),
                "flags": [f.code.value for f in sale.flags], "protocol": self.protocol.value})
            self._enter_version(sale)
            self._notify(sale)
            return self._after_version(sale, corrected=False)

    def _same_again(self, sale: Sale) -> EngineResult:
        return self._res("unchanged",
                         f"Sale {sale.sale_id} already has exactly these values; no new sale was created. "
                         "Continue from its current state.",
                         sale, next_step=self._next_step_for(sale), with_readback=True)

    def _parse(self, seller_name: Any, crop: Any, moisture_pct: Any, rate: Any, total_kg: Any,
               tonnes: Any, quintals: Any, extra_kg: Any) -> tuple[Optional[SaleValues], list[str]]:
        missing: list[str] = []
        name = None
        if seller_name is None or (isinstance(seller_name, str) and not seller_name.strip()):
            missing.append("seller_name")
        else:
            name = clean_name(seller_name)
        crop_key = "wheat" if crop is None else str(crop).strip().lower()
        if self.settings.rule_for(crop_key) is None:
            raise InputError("crop", f"Crop '{crop_key}' is not configured. Supported: {', '.join(self.settings.crops)}.")
        weight = resolve_weight(total_kg, tonnes, quintals, extra_kg)
        if weight is None:
            missing.append("weight (quintals and extra_kg, or total_kg)")
        moisture = None
        if moisture_pct is None:
            missing.append("moisture_pct")
        else:
            moisture = to_decimal(moisture_pct, "moisture_pct", allow_zero=True)
        rate_d = None
        if rate is None:
            missing.append("rate_per_quintal")
        else:
            rate_d = to_decimal(rate, "rate_per_quintal")
        if missing:
            return None, missing
        assert name and weight is not None and moisture is not None and rate_d is not None
        return SaleValues(crop_key, name, weight, moisture, rate_d), []

    # ------------------------------------------------------------------ state entry
    def _enter_version(self, sale: Sale) -> None:
        """Decide what a freshly drafted version does next (called after propose/correct)."""
        sale.confirmations.clear()
        sale.first_confirmation_at = None
        sale.both_confirmed_at = None
        sale.readback_started_at = None
        if sale.open_clarify:
            sale.state = SaleState.DRAFT
            self.audit.append("clarification_needed", sale_id=sale.sale_id, actor="engine", data={
                "version": sale.version, "flags": [f.code.value for f in sale.open_clarify]})
            return
        if sale.protocol.needs_confirmation:
            now = self._clock()
            sale.state = SaleState.AWAITING_CONFIRMATION
            sale.readback_started_at = now
            if sale.first_readback_at is None:
                sale.first_readback_at = now
            self.audit.append("readback_issued", sale_id=sale.sale_id, actor="engine", data={
                "version": sale.version, "flags": [f.code.value for f in sale.flags]})
            return
        # open loop: no read-back and no confirmation
        if sale.open_approval:
            self._request_approval(sale)
        else:
            self._commit(sale, reason="open_loop_clean")

    def _after_version(self, sale: Sale, *, corrected: bool) -> EngineResult:
        verb = "corrected" if corrected else "drafted"
        v = sale.version
        if sale.state is SaleState.DRAFT:
            texts = " ".join(f.message for f in sale.open_clarify)
            return self._res("needs_clarification",
                             f"Do not read back yet. {texts} Ask the operator to re-check, then call correct_receipt with the corrected value.",
                             sale, next_step="ask_operator_to_recheck", retryable=True)
        if sale.state is SaleState.AWAITING_CONFIRMATION:
            msg = (f"Receipt {verb} (version {v})"
                   + (". Earlier confirmations no longer count" if corrected else "")
                   + ". Read the 'readback' to the seller word for word, in the language the operator spoke when giving the sale, or the seller's "
                   "language once the seller has spoken (say_in_hindi, say_in_punjabi or say_in_english); never choose the language from a name. "
                   "Its numbers are already written the way people say them: do not spell digits and do not change any number. "
                   f"Then ask the SELLER to confirm, then ask the OPERATOR to confirm. "
                   f"After each answer call record_confirmation with version={v}.")
            if sale.open_approval:
                msg += (" Tell both parties plainly: " + " ".join(f.message for f in sale.open_approval)
                        + " A supervisor must approve it after both confirm.")
            return self._res("ok", msg, sale, next_step="read_back_and_ask_seller", with_readback=True)
        if sale.state is SaleState.COMMITTED:
            return self._res("ok",
                             f"Receipt {sale.receipt.receipt_id if sale.receipt else ''} is saved. "
                             "Tell the operator only that it is saved and give the receipt number. Do not read the values back.",
                             sale, next_step="announce_saved")
        if sale.state is SaleState.PENDING_APPROVAL:
            return self._res("ok",
                             "A rule flag needs supervisor approval: " + " ".join(f.message for f in sale.open_approval)
                             + " It has been sent to the supervisor. Tell the operator it is NOT final until approved.",
                             sale, next_step="announce_pending_supervisor")
        return self._res("ok", f"State is {sale.state.value}.", sale)

    def _next_step_for(self, sale: Sale) -> str:
        return {
            SaleState.DRAFT: "ask_operator_to_recheck",
            SaleState.AWAITING_CONFIRMATION: "ask_" + (sale.waiting_for[0] if sale.waiting_for else "seller") + "_to_confirm",
            SaleState.PENDING_APPROVAL: "announce_pending_supervisor",
            SaleState.COMMITTED: "announce_committed",
        }.get(sale.state, "nothing_to_do")

    # ------------------------------------------------------------------ correct
    def correct(self, sale_id: Optional[str] = None, *, seller_name: Any = None, crop: Any = None,
                moisture_pct: Any = None, rate_per_quintal: Any = None, total_kg: Any = None,
                tonnes: Any = None, quintals: Any = None, extra_kg: Any = None,
                reason: str = "", actor: str = "agent") -> EngineResult:
        if (blocked := self._blocked()) is not None:
            return blocked
        with self._lock:
            # With no id, fall back to the latest sale so a late correction gets guidance, not "not found".
            sale = self._find(sale_id, _ACTIVE) or (self._latest() if not sale_id else None)
            if sale is None:
                return self._not_found(sale_id, "No open sale to correct.")
            if sale.state not in _ACTIVE:
                return self._res("wrong_state",
                                 f"Sale {sale.sale_id} is {sale.state.value} and can no longer be corrected. "
                                 + ("Call cancel_receipt, then propose_receipt again." if sale.state is SaleState.PENDING_APPROVAL
                                    else "Call undo_receipt if it was just committed, then propose_receipt again." if sale.state is SaleState.COMMITTED
                                    else "Start a new sale with propose_receipt."),
                                 sale, next_step="cancel_or_undo_then_repropose")
            try:
                v = sale.values
                new_name = clean_name(seller_name) if seller_name is not None else v.seller_name
                new_crop = v.crop
                if crop is not None:
                    new_crop = str(crop).strip().lower()
                    if self.settings.rule_for(new_crop) is None:
                        raise InputError("crop", f"Crop '{new_crop}' is not configured. Supported: {', '.join(self.settings.crops)}.")
                weight = resolve_weight(total_kg, tonnes, quintals, extra_kg)
                new_moisture = to_decimal(moisture_pct, "moisture_pct", allow_zero=True) if moisture_pct is not None else v.moisture_pct
                new_rate = to_decimal(rate_per_quintal, "rate_per_quintal") if rate_per_quintal is not None else v.rate_per_quintal
            except InputError as e:
                return self._res("invalid_value", f"{e} Ask the operator to repeat that value, then call correct_receipt again.",
                                 sale, next_step="ask_operator_to_repeat", retryable=True, extra={"field": e.field})
            provided = any(x is not None for x in (seller_name, crop, moisture_pct, rate_per_quintal,
                                                   total_kg, tonnes, quintals, extra_kg))
            if not provided:
                return self._res("missing_fields", "Say which value changes: pass at least one field to correct_receipt.",
                                 sale, next_step="ask_what_to_correct", retryable=True, extra={"missing": ["any field"]})
            new_values = SaleValues(new_crop, new_name, weight if weight is not None else v.total_kg,
                                    new_moisture, new_rate)
            if new_values.same_as(v):
                return self._same_again(sale)
            before = v.to_dict()
            sale.version += 1
            sale.values = new_values
            sale.flags = evaluate_flags(new_values, sale.scale_kg, self.settings)
            sale.history.append(VersionRecord(sale.version, new_values, list(sale.flags), self._clock(), reason or "corrected"))
            self.audit.append("sale_corrected", sale_id=sale.sale_id, actor=actor, data={
                "version": sale.version, "before": before, "after": new_values.to_dict(), "reason": reason,
                "flags": [f.code.value for f in sale.flags]})
            self._enter_version(sale)
            self._notify(sale)
            return self._after_version(sale, corrected=True)

    # ------------------------------------------------------------------ confirmations
    def mark_readback_started(self, sale_id: Optional[str] = None, *, version: Optional[int] = None,
                              at: Optional[float] = None) -> bool:
        """Optional: the audio layer reports when the read-back actually began to play, so the
        confirmation-time metric starts at speech rather than at the tool result."""
        if self.replaced:
            return False
        with self._lock:
            sale = self._find(sale_id, _ACTIVE)
            if sale is None or sale.state is not SaleState.AWAITING_CONFIRMATION:
                return False
            if version is not None and version != sale.version:
                return False
            t = self._clock() if at is None else at
            if sale.readback_started_at is not None and t < sale.readback_started_at:
                return False
            if any(c.at < t for c in sale.confirmations.values()):
                return False
            was_first = sale.first_readback_at == sale.readback_started_at and sale.version == 1
            sale.readback_started_at = t
            if was_first:
                sale.first_readback_at = t
            self.audit.append("readback_spoken", sale_id=sale.sale_id, actor="audio", data={"version": sale.version, "at": t})
            self._persist(sale)
            return True

    def record_confirmation(self, sale_id: Optional[str] = None, *, party: Any, decision: Any = "confirm",
                            version: Any = None, method: Any = "voice", evidence: Any = "",
                            actor: str = "agent") -> EngineResult:
        if (blocked := self._blocked()) is not None:
            return blocked
        with self._lock:
            if not self.protocol.needs_confirmation:
                return self._res("not_applicable", "This session does not use read-back confirmation.", next_step="nothing_to_do")
            try:
                p = Party(str(party).strip().lower())
            except ValueError:
                return self._res("invalid_value", "party must be 'seller' or 'operator'.", retryable=True, extra={"field": "party"})
            dec = str(decision).strip().lower()
            if dec not in ("confirm", "reject"):
                return self._res("invalid_value", "decision must be 'confirm' or 'reject'.", retryable=True, extra={"field": "decision"})
            meth = str(method).strip().lower() if method else "voice"
            if meth not in ("voice", "tap"):
                meth = "voice"
            sale = self._find(sale_id, _ACTIVE)
            if sale is None or sale.state not in _ACTIVE:
                latest = sale or (self._latest() if not sale_id else None)
                if latest is None:
                    return self._not_found(sale_id, "There is no sale to confirm.")
                return self._res("already_done",
                                 f"No sale is waiting for confirmation. Sale {latest.sale_id} is {latest.state.value}. Do not ask again.",
                                 latest, next_step=self._next_step_for(latest))
            if sale.state is SaleState.DRAFT:
                return self._res("needs_clarification",
                                 "A value must be re-checked first: " + " ".join(f.message for f in sale.open_clarify)
                                 + " Do not take confirmations yet.", sale, next_step="ask_operator_to_recheck", retryable=True)
            try:
                ver = sale.version if version is None else int(version)
            except (TypeError, ValueError):
                return self._res("invalid_value", "version must be a whole number.", sale, retryable=True, extra={"field": "version"})
            if ver != sale.version:
                self.audit.append("confirmation_stale", sale_id=sale.sale_id, actor=actor, data={
                    "party": p.value, "heard_version": ver, "current_version": sale.version})
                return self._res("stale_version",
                                 f"That confirmation was for version {ver}, but the receipt is now version {sale.version}. "
                                 f"Read back version {sale.version} and ask again.",
                                 sale, next_step="read_back_and_ask_seller", retryable=True, with_readback=True)
            now = self._clock()
            existing = sale.confirmations.get(p)
            if dec == "confirm" and existing is not None and existing.decision == "confirm":
                other = [w for w in sale.waiting_for if w != p.value]
                return self._res("already_done", f"The {p.value} already confirmed version {sale.version}."
                                 + (f" Waiting for the {other[0]}." if other else ""),
                                 sale, next_step=("ask_" + other[0] + "_to_confirm") if other else "nothing_to_do")
            conf = Confirmation(p, sale.version, dec, meth, now, str(evidence or "")[:200])
            self.audit.append("confirmation_recorded", sale_id=sale.sale_id, actor=actor, data=conf.to_dict())
            if dec == "reject":
                sale.confirmations.pop(p, None)
                sale.rejections += 1
                self._notify(sale)
                return self._res("ok",
                                 f"The {p.value} did not agree to version {sale.version}. Ask what is wrong, then call correct_receipt "
                                 "with the corrected value(s). If the sale is off, call cancel_receipt.",
                                 sale, next_step="ask_what_to_correct")
            sale.confirmations[p] = conf
            if sale.first_confirmation_at is None:
                sale.first_confirmation_at = now
            remaining = sale.waiting_for
            if remaining:
                self._notify(sale)
                return self._res("ok", f"The {p.value} confirmed version {sale.version}. Now ask the {remaining[0]} to confirm.",
                                 sale, next_step=f"ask_{remaining[0]}_to_confirm")
            # both parties confirmed this version
            sale.both_confirmed_at = now
            self.audit.append("both_confirmed", sale_id=sale.sale_id, actor="engine", data={
                "version": sale.version, "confirmation_time_s": sale.metrics()["confirmation_time_s"]})
            if sale.open_approval:
                self._request_approval(sale)
                self._notify(sale)
                return self._res("ok",
                                 f"Both parties confirmed version {sale.version}, but a rule flag needs supervisor approval: "
                                 + " ".join(f.message for f in sale.open_approval)
                                 + " It has been sent to the supervisor. Tell both parties it is NOT final until the supervisor approves.",
                                 sale, next_step="announce_pending_supervisor")
            self._commit(sale, reason="both_confirmed")
            self._notify(sale)
            rid = sale.receipt.receipt_id if sale.receipt else ""
            return self._res("ok",
                             f"Both parties confirmed version {sale.version}. Receipt {rid} is committed and its text is ready for the seller "
                             f"(this prototype does not send it to anyone). "
                             f"Tell both parties it is done and can be undone within {int(self.settings.undo_window_s)} seconds.",
                             sale, next_step="announce_committed")

    # ------------------------------------------------------------------ approvals
    def _request_approval(self, sale: Sale) -> None:
        now = self._clock()
        sale.state = SaleState.PENDING_APPROVAL
        approval_id = f"APR-{sale.sale_id.split('-')[-1]}"
        sale.approval = Approval(approval_id, sale.sale_id, sale.version, list(sale.open_approval), now)
        self._approvals[approval_id] = sale.sale_id
        self.audit.append("approval_requested", sale_id=sale.sale_id, actor="engine", data={
            "approval_id": approval_id, "version": sale.version, "flags": [f.code.value for f in sale.open_approval]})

    def approve(self, *, approver: str, sale_id: Optional[str] = None, approval_id: Optional[str] = None,
                note: str = "", source: str = "api") -> EngineResult:
        return self._decide("approve", approver, sale_id, approval_id, note, source)

    def deny(self, *, approver: str, sale_id: Optional[str] = None, approval_id: Optional[str] = None,
             note: str = "", source: str = "api") -> EngineResult:
        return self._decide("deny", approver, sale_id, approval_id, note, source)

    def _decidable(self, approver: str, sale_id: Optional[str], approval_id: Optional[str]
                   ) -> tuple[Optional[Sale], str, Optional[EngineResult]]:
        """The checks every supervisor decision shares, whichever way it arrives (one step, or the typed two-step): who is deciding, which
        approval, whether it is still open, and that it is not the operator who took the sale. Returns the sale, or a refusal."""
        who = (approver or "").strip()
        if not who:
            return None, who, self._res("refused", "An approver identity is required.", next_step="provide_identity")
        sid = sale_id
        if approval_id:  # an approval id that names nothing is an error, never "the latest pending sale"
            aid = str(approval_id).strip().upper()
            sid = self._approvals.get(aid)
            if sid is None:
                return None, who, self._res("not_found", f"No approval has the id {aid}.", next_step="nothing_to_do", extra={"approval_id": aid})
        sale = self._find(sid, (SaleState.PENDING_APPROVAL,))
        if sale is None or sale.approval is None:
            return None, who, self._not_found(sid, "No sale is waiting for approval.")
        if sale.approval.status == "withdrawn":
            return None, who, self._res("wrong_state", f"Approval {sale.approval.approval_id} was withdrawn because the sale was cancelled.",
                                        sale, next_step="nothing_to_do")
        return sale, who, None

    def _decide(self, decision: str, approver: str, sale_id: Optional[str], approval_id: Optional[str],
                note: str, source: str, via: str = "") -> EngineResult:
        if (blocked := self._blocked()) is not None:
            return blocked
        with self._lock:
            sale, who, refusal = self._decidable(approver, sale_id, approval_id)
            if refusal is not None or sale is None or sale.approval is None:
                return refusal  # type: ignore[return-value]
            if sale.approval.status != "pending":
                same = (sale.approval.status == "approved") == (decision == "approve")
                return self._res("already_done" if same else "wrong_state",
                                 f"Approval {sale.approval.approval_id} was already {sale.approval.status} by {sale.approval.decided_by}.",
                                 sale, next_step="nothing_to_do")
            if who.casefold() == sale.operator_id.casefold():
                self.audit.append("approval_refused", sale_id=sale.sale_id, actor=who, data={"reason": "self_approval"})
                return self._res("refused", "The operator who took the sale cannot approve it. A different supervisor must decide.",
                                 sale, next_step="ask_other_supervisor")
            now = self._clock()
            ap = sale.approval
            ap.decided_by, ap.decided_at, ap.note, ap.source = who, now, (note or "")[:300], source
            self._challenges.pop(ap.approval_id, None)  # a decision, by any path, closes any open typed confirmation
            extra = {"via": via} if via else {}
            if decision == "approve":
                ap.status = "approved"
                self.audit.append("approval_decided", sale_id=sale.sale_id, actor=who, data={
                    "approval_id": ap.approval_id, "decision": "approved", "note": ap.note, "source": source, **extra})
                self._commit(sale, reason="supervisor_approved", approver=who)
                self._notify(sale)
                return self._res("ok", f"Approved by {who}. Receipt {sale.receipt.receipt_id if sale.receipt else ''} is committed.",
                                 sale, next_step="announce_committed")
            ap.status = "denied"
            sale.state = SaleState.DENIED
            sale.terminal_at = now
            sale.terminal_note = ap.note
            self.audit.append("approval_decided", sale_id=sale.sale_id, actor=who, data={
                "approval_id": ap.approval_id, "decision": "denied", "note": ap.note, "source": source, **extra})
            self._notify(sale)
            return self._res("ok", f"Denied by {who}. The sale was not recorded.", sale, next_step="announce_denied")

    # ------------------------------------------------------------------ typed two-step decisions (for a chat agent)
    MAX_REQUEST_MESSAGE = 1000  # characters of the supervisor's message read when a decision is started
    MAX_CONFIRM_MESSAGE = 300  # a typed confirmation is short; a long text may be a copy of the whole conversation, which holds the code
    CHALLENGE_TRIES = 3
    MAX_CHALLENGES_PER_APPROVAL = 10  # a looping caller cannot write unlimited audit entries; a person never needs ten

    def _refuse_challenge(self, sale: Sale, who: str, reason: str, message: str, *, next_step: str,
                          status: str = "refused", log: bool = True) -> EngineResult:
        """A refused start or confirm. Written to the audit log (up to five per approval, so a looping caller cannot fill it)."""
        aid = sale.approval.approval_id if sale.approval else sale.sale_id
        if log and self._challenge_refusals.get(aid, 0) < 5:
            self._challenge_refusals[aid] = self._challenge_refusals.get(aid, 0) + 1
            self.audit.append("approval_challenge_refused", sale_id=sale.sale_id, actor=who, data={"approval_id": aid, "reason": reason})
        return self._res(status, message, sale, next_step=next_step)

    def request_decision(self, *, action: str, approver: str, message: str, sale_id: Optional[str] = None,
                         approval_id: Optional[str] = None, note: str = "", source: str = "api") -> EngineResult:
        """Step one of a typed decision. Decides nothing. `message` is the supervisor's own message, as the platform recorded it.
        If it clearly asks for this action on this sale, a code is issued that only the supervisor can type back."""
        if (blocked := self._blocked()) is not None:
            return blocked
        if action not in ac.ACTIONS:
            return self._res("invalid_value", "The action must be approve or deny.", next_step="provide_action")
        with self._lock:
            sale, who, refusal = self._decidable(approver, sale_id, approval_id)
            if refusal is not None or sale is None or sale.approval is None:
                return refusal  # type: ignore[return-value]
            ap = sale.approval
            if ap.status != "pending":
                return self._res("already_done" if (ap.status == "approved") == (action == "approve") else "wrong_state",
                                 f"Approval {ap.approval_id} was already {ap.status} by {ap.decided_by}.", sale, next_step="nothing_to_do")
            if who.casefold() == sale.operator_id.casefold():
                self.audit.append("approval_refused", sale_id=sale.sale_id, actor=who, data={"reason": "self_approval"})
                return self._res("refused", "The operator who took the sale cannot approve it. A different supervisor must decide.",
                                 sale, next_step="ask_other_supervisor")
            text = message or ""
            if len(text) > self.MAX_REQUEST_MESSAGE:
                return self._refuse_challenge(sale, who, "message_too_long", "That message is too long for me to check. Please send a short one, "
                                              f"for example: {action} {sale.sale_id}.", next_step="ask_supervisor_to_restate")
            why = ac.check_request(text, action, sale.sale_id)
            if why is not None:
                return self._refuse_challenge(sale, who, "intent_not_clear", why, next_step="ask_supervisor_to_restate")
            issued = self._challenge_issued.get(ap.approval_id, 0)
            if issued >= self.MAX_CHALLENGES_PER_APPROVAL:
                return self._refuse_challenge(sale, who, "too_many_requests", "A confirmation code has already been asked for this sale too many "
                                              "times. Please decide it in the Saakshi supervisor panel.", next_step="use_supervisor_panel")
            self._challenge_issued[ap.approval_id] = issued + 1
            now = self._clock()
            self._purge_challenges(now)
            code = f"{secrets.randbelow(10 ** ac.CODE_DIGITS):0{ac.CODE_DIGITS}d}"
            self._challenges[ap.approval_id] = _Challenge(  # replaces an earlier one for this approval
                ap.approval_id, action, who, sale.version, code, now + self._challenge_ttl_s, self.CHALLENGE_TRIES,
                (note or "")[:300], source)
            self.audit.append("approval_challenge_issued", sale_id=sale.sale_id, actor=who, data={
                "approval_id": ap.approval_id, "action": action, "version": sale.version,
                "expires_in_s": self._challenge_ttl_s, "source": source})
            typed = ac.phrase(action, sale.sale_id, code)
            verb = "approve" if action == "approve" else "deny"
            return self._res(
                "confirmation_needed",
                f"Nothing has been decided. To {verb} {sale.sale_id} ({inr(sale.amount)}), {who} must type exactly: {typed} "
                f"It works once, for {self._challenge_ttl_s / 60:g} minutes, and only for {who}.",
                sale, next_step="ask_supervisor_to_type_phrase",
                extra={"challenge": {"action": action, "phrase": typed, "expires_in_s": self._challenge_ttl_s,
                                     "tries": self.CHALLENGE_TRIES, "approval_id": ap.approval_id}})

    def confirm_decision(self, *, approver: str, message: str, sale_id: Optional[str] = None, approval_id: Optional[str] = None,
                         note: str = "", source: str = "api") -> EngineResult:
        """Step two. `message` is the supervisor's own latest message as the platform recorded it. The decision is applied only when it
        holds the phrase issued in step one, for the same supervisor, the same sale version, within the time limit, and only once."""
        if (blocked := self._blocked()) is not None:
            return blocked
        with self._lock:
            sale, who, refusal = self._decidable(approver, sale_id, approval_id)
            if refusal is not None or sale is None or sale.approval is None:
                return refusal  # type: ignore[return-value]
            ap = sale.approval
            if ap.status != "pending":
                return self._res("already_done", f"Approval {ap.approval_id} was already {ap.status} by {ap.decided_by}.",
                                 sale, next_step="nothing_to_do")
            now = self._clock()
            self._purge_challenges(now)
            ch = self._challenges.get(ap.approval_id)
            if ch is None:
                return self._refuse_challenge(sale, who, "no_open_challenge", "There is no open confirmation for this sale (it may have expired). "
                                              "Ask to approve or deny it again to get a new code.", next_step="ask_supervisor_to_restate",
                                              status="wrong_state")
            if who.casefold() != ch.approver.casefold():
                return self._refuse_challenge(sale, who, "different_supervisor", "That confirmation was started by someone else. "
                                              "Only the supervisor who asked can type it.", next_step="ask_supervisor_to_restate")
            if sale.version != ch.version or ap.version != ch.version:
                del self._challenges[ap.approval_id]
                return self._refuse_challenge(sale, who, "sale_changed", "The sale changed after the code was issued, so it no longer applies. "
                                              "Ask to approve or deny it again.", next_step="ask_supervisor_to_restate", status="stale_version")
            text = message or ""
            typed = ac.phrase(ch.action, sale.sale_id, ch.code)
            if len(text) > self.MAX_CONFIRM_MESSAGE:
                return self._refuse_challenge(sale, who, "message_too_long", "That message is too long to be a confirmation. "
                                              f"Send only: {typed}", next_step="ask_supervisor_to_type_phrase")
            if not ac.phrase_in(text, ch.action, sale.sale_id, ch.code):
                if not ac.looks_like_an_attempt(text, sale.sale_id):  # nothing like the phrase: not counted against the tries
                    return self._refuse_challenge(sale, who, "no_phrase", f"I do not see the confirmation in the last message. To {ch.action} "
                                                  f"{sale.sale_id}, type exactly: {typed}", next_step="ask_supervisor_to_type_phrase")
                ch.tries_left -= 1
                if ch.tries_left <= 0:
                    del self._challenges[ap.approval_id]
                    return self._refuse_challenge(sale, who, "too_many_tries", "That did not match, and there are no tries left. "
                                                  "Ask to approve or deny again to get a new code.", next_step="ask_supervisor_to_restate")
                return self._refuse_challenge(sale, who, "wrong_phrase", f"That did not match. {ch.tries_left} tries left. "
                                              f"Type exactly: {typed}", next_step="ask_supervisor_to_type_phrase")
            del self._challenges[ap.approval_id]  # single use
            return self._decide(ch.action, who, sale.sale_id, ap.approval_id, note or ch.note, source if source != "api" else ch.source, via="typed_confirmation")

    def _purge_challenges(self, now: float) -> None:
        for aid in [a for a, c in self._challenges.items() if c.expires_at <= now]:
            del self._challenges[aid]

    # ------------------------------------------------------------------ commit / undo / cancel
    def _commit(self, sale: Sale, *, reason: str, approver: Optional[str] = None) -> None:
        """The only place a sale becomes final. Idempotent."""
        if sale.state is SaleState.COMMITTED:
            return
        now = self._clock()
        sale.state = SaleState.COMMITTED
        sale.committed_at = now
        sale.terminal_at = None
        sale.commit_reason = reason
        sale.undo_deadline = now + self.settings.undo_window_s
        rid = f"R{datetime.fromtimestamp(now, IST):%Y%m%d}-{sale.sale_id.split('-')[-1]}"
        entry = self.audit.append("receipt_committed", sale_id=sale.sale_id, actor="engine", data={
            "receipt_id": rid, "version": sale.version, "values": sale.values.to_dict(), "reason": reason,
            "approver": approver, "flags": [f.code.value for f in sale.flags],
            "confirmations": {p.value: {"method": c.method, "at": c.at} for p, c in sale.confirmations.items()}})
        verify = entry["hash"][:10]
        sale.receipt = Receipt(rid, self._receipt_text(sale, rid, verify, approver), verify, now)
        self.audit.append("receipt_sent", sale_id=sale.sale_id, actor="engine", data={
            "channel": sale.receipt.sent_via, "receipt_id": rid, "text": sale.receipt.text})

    def _receipt_text(self, sale: Sale, rid: str, verify: str, approver: Optional[str]) -> str:
        d = sale.values.display()
        conf = ", ".join(f"{p.value} ({c.method})" for p, c in sale.confirmations.items()) or "not required in this mode"
        lines = [
            f"SAAKSHI RECEIPT {rid}",
            f"Seller: {d['seller']}",
            f"Crop: {d['crop']}",
            f"Weight: {d['weight']}",
            f"Moisture: {d['moisture']}",
            f"Rate: {d['rate']}",
            f"Amount: {d['amount']}",
            f"Confirmed by: {conf}",
        ]
        if approver:
            lines.append(f"Approved by: {approver}")
        lines += [f"Verify code: {verify}"]
        if self.public_url:
            lines.append(f"Check: {self.public_url}/r/{rid}?c={verify}")
        lines.append("Record aid only. The official form remains the legal record.")
        return "\n".join(lines)

    def undo(self, sale_id: Optional[str] = None, *, by: str = "operator", reason: str = "",
             actor: str = "agent") -> EngineResult:
        if (blocked := self._blocked()) is not None:
            return blocked
        with self._lock:
            sale = self._find(sale_id, (SaleState.COMMITTED,))
            if sale is None:
                return self._not_found(sale_id, "There is no committed receipt to undo.")
            if sale.state is SaleState.UNDONE:
                return self._res("already_done", f"Receipt for {sale.sale_id} was already undone.", sale, next_step="nothing_to_do")
            if sale.state is not SaleState.COMMITTED:
                return self._res("wrong_state", f"Sale {sale.sale_id} is {sale.state.value}; only a committed receipt can be undone.",
                                 sale, next_step="nothing_to_do")
            now = self._clock()
            assert sale.undo_deadline is not None
            if now > sale.undo_deadline:
                self.audit.append("undo_refused", sale_id=sale.sale_id, actor=by, data={"reason": "window_closed"})
                return self._res("undo_window_closed",
                                 f"The {int(self.settings.undo_window_s)}-second undo window has closed. A supervisor must void this receipt.",
                                 sale, next_step="ask_supervisor_to_void")
            sale.state = SaleState.UNDONE
            sale.terminal_at = now
            sale.terminal_note = (reason or "")[:300]
            if sale.receipt:
                sale.receipt.voided_at = now
            self.audit.append("receipt_undone", sale_id=sale.sale_id, actor=by, data={
                "receipt_id": sale.receipt.receipt_id if sale.receipt else None, "reason": reason})
            self._notify(sale)
            return self._res("ok", "The receipt was undone and voided. Start again with propose_receipt if the sale should be recorded.",
                             sale, next_step="propose_again_if_needed")

    def cancel(self, sale_id: Optional[str] = None, *, reason: str = "", actor: str = "agent") -> EngineResult:
        if (blocked := self._blocked()) is not None:
            return blocked
        with self._lock:
            sale = self._find(sale_id, _ACTIVE + (SaleState.PENDING_APPROVAL,))
            if sale is None:
                return self._not_found(sale_id, "There is no open sale to cancel.")
            if sale.state is SaleState.CANCELLED:
                return self._res("already_done", f"Sale {sale.sale_id} was already cancelled.", sale, next_step="nothing_to_do")
            if sale.state not in _ACTIVE + (SaleState.PENDING_APPROVAL,):
                return self._res("wrong_state",
                                 f"Sale {sale.sale_id} is {sale.state.value} and cannot be cancelled."
                                 + (" Use undo_receipt." if sale.state is SaleState.COMMITTED else ""),
                                 sale, next_step="nothing_to_do")
            now = self._clock()
            if sale.approval and sale.approval.status == "pending":
                sale.approval.status = "withdrawn"
                sale.approval.decided_at = now
            sale.state = SaleState.CANCELLED
            sale.terminal_at = now
            sale.terminal_note = (reason or "")[:300]
            self.audit.append("sale_cancelled", sale_id=sale.sale_id, actor=actor, data={"reason": reason})
            self._notify(sale)
            return self._res("ok", f"Sale {sale.sale_id} was cancelled. Nothing was recorded.", sale, next_step="nothing_to_do")

    # ------------------------------------------------------------------ status
    def status(self, sale_id: Optional[str] = None) -> EngineResult:
        with self._lock:
            sale = self._find(sale_id, _ACTIVE) if not sale_id else self._find(sale_id, ())
            if sale is None and not sale_id:
                sale = self._latest()
            if sale is None:
                return self._not_found(sale_id, "No sale has been started yet.")
            return self._res("ok", self._status_text(sale), sale, next_step=self._next_step_for(sale),
                             with_readback=sale.state is SaleState.AWAITING_CONFIRMATION)

    def _status_text(self, sale: Sale) -> str:
        s = sale.state
        if s is SaleState.DRAFT:
            return "Waiting for the operator to re-check: " + " ".join(f.message for f in sale.open_clarify)
        if s is SaleState.AWAITING_CONFIRMATION:
            return (f"Version {sale.version} is waiting for confirmation from: {', '.join(sale.waiting_for)}."
                    + (" Read the readback again if it was interrupted." if not sale.confirmations else ""))
        if s is SaleState.PENDING_APPROVAL:
            return "Both parties confirmed. Waiting for a supervisor to approve; not final."
        if s is SaleState.COMMITTED:
            return f"Committed as {sale.receipt.receipt_id if sale.receipt else ''}."
        return f"Sale {sale.sale_id} is {s.value}."

    def status_note(self, sale_id: Optional[str] = None) -> str:
        """One line the audio bridge can inject after an interruption cancelled a tool call."""
        with self._lock:
            sale = self._find(sale_id, ()) if sale_id else (self._find(None, _ACTIVE) or self._latest())
            if sale is None:
                return "[system] No sale has been recorded yet in this session."
            extra = f" waiting_for={','.join(sale.waiting_for)}" if sale.waiting_for else ""
            flags = f" flags={','.join(f.code.value for f in sale.flags)}" if sale.flags else ""
            rid = f" receipt={sale.receipt.receipt_id}" if sale.receipt and sale.state is SaleState.COMMITTED else ""
            return (f"[system] Authoritative state: sale {sale.sale_id} version {sale.version} is {sale.state.value}.{extra}{flags}{rid} "
                    "Say nothing is done unless the state is committed.")

    def _not_found(self, sale_id: Optional[str], message: str) -> EngineResult:
        extra = {"sale_id": sale_id} if sale_id else {}
        return self._res("not_found", message + (f" (id: {sale_id})" if sale_id else ""), next_step="nothing_to_do", extra=extra)
