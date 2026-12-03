"""Data model for a sale record. Plain dataclasses; no I/O."""
from __future__ import annotations

import enum
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Optional

from .fmt import dstr, format_indian, inr, money, weight_display


class Party(str, enum.Enum):
    OPERATOR = "operator"
    SELLER = "seller"


class SaleState(str, enum.Enum):
    DRAFT = "draft"  # has a value that must be re-checked before any read-back
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    PENDING_APPROVAL = "pending_approval"  # confirmed, but a rule flag needs a supervisor
    COMMITTED = "committed"
    DENIED = "denied"  # supervisor refused
    CANCELLED = "cancelled"
    UNDONE = "undone"  # committed, then undone inside the undo window

    @property
    def terminal(self) -> bool:
        return self in (SaleState.COMMITTED, SaleState.DENIED, SaleState.CANCELLED, SaleState.UNDONE)


class Protocol(str, enum.Enum):
    CLOSED_LOOP = "closed_loop"  # read-back and two-party confirmation
    OPEN_LOOP = "open_loop"  # single-pass voice entry: commit as soon as the draft is clean
    OPEN_LOOP_EXTRA_TURN = "open_loop_extra_turn"  # same, plus an unrelated extra turn (control)

    @property
    def needs_confirmation(self) -> bool:
        return self is Protocol.CLOSED_LOOP


class Severity(str, enum.Enum):
    CLARIFY = "clarify"  # value looks like a mishearing: re-check before read-back
    APPROVAL = "approval"  # rule exception: a supervisor must approve before commit


class FlagCode(str, enum.Enum):
    IMPLAUSIBLE_WEIGHT = "IMPLAUSIBLE_WEIGHT"
    IMPLAUSIBLE_RATE = "IMPLAUSIBLE_RATE"
    IMPLAUSIBLE_MOISTURE = "IMPLAUSIBLE_MOISTURE"
    BELOW_REFERENCE_RATE = "BELOW_REFERENCE_RATE"
    ABOVE_MOISTURE_LIMIT = "ABOVE_MOISTURE_LIMIT"
    SCALE_MISMATCH = "SCALE_MISMATCH"


@dataclass(frozen=True)
class Flag:
    code: FlagCode
    severity: Severity
    message: str
    impact_inr: Optional[str] = None  # rupees this exception is worth on this sale, for the supervisor (below-reference rate: the gap; moisture: the usual value cut)

    def to_dict(self) -> dict[str, str]:
        d = {"code": self.code.value, "severity": self.severity.value, "message": self.message}
        if self.impact_inr is not None:
            d["impact_inr"] = self.impact_inr
        return d


@dataclass(frozen=True)
class SaleValues:
    crop: str
    seller_name: str
    total_kg: Decimal
    moisture_pct: Decimal
    rate_per_quintal: Decimal

    @property
    def name_key(self) -> str:
        return " ".join(self.seller_name.split()).casefold()

    def same_as(self, other: "SaleValues") -> bool:
        return (
            self.crop == other.crop
            and self.name_key == other.name_key
            and self.total_kg == other.total_kg
            and self.moisture_pct == other.moisture_pct
            and self.rate_per_quintal == other.rate_per_quintal
        )

    @property
    def amount(self) -> Decimal:
        return money(self.total_kg / Decimal(100) * self.rate_per_quintal)

    def to_dict(self) -> dict[str, str]:
        return {
            "crop": self.crop,
            "seller_name": self.seller_name,
            "total_kg": dstr(self.total_kg) or "",
            "moisture_pct": dstr(self.moisture_pct) or "",
            "rate_per_quintal": dstr(self.rate_per_quintal) or "",
            "amount": dstr(self.amount) or "",
        }

    def display(self) -> dict[str, str]:
        return {
            "crop": self.crop,
            "seller": self.seller_name,
            "weight": weight_display(self.total_kg),
            "moisture": f"{dstr(self.moisture_pct)}%",
            "rate": f"{inr(self.rate_per_quintal)} per quintal",
            "amount": inr(self.amount),
        }


@dataclass
class Confirmation:
    party: Party
    version: int
    decision: str  # "confirm" | "reject"
    method: str  # "voice" | "tap"
    at: float
    evidence: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "party": self.party.value, "version": self.version, "decision": self.decision,
            "method": self.method, "at": self.at, "evidence": self.evidence,
        }


@dataclass
class Approval:
    approval_id: str
    sale_id: str
    version: int
    flags: list[Flag]
    requested_at: float
    status: str = "pending"  # pending | approved | denied | withdrawn
    decided_by: Optional[str] = None
    decided_at: Optional[float] = None
    note: str = ""
    source: str = ""  # which channel decided: web | gemini_enterprise | api

    def to_dict(self) -> dict[str, Any]:
        return {
            "approval_id": self.approval_id, "sale_id": self.sale_id, "version": self.version,
            "flags": [f.to_dict() for f in self.flags], "requested_at": self.requested_at,
            "status": self.status, "decided_by": self.decided_by, "decided_at": self.decided_at,
            "note": self.note, "source": self.source,
        }


@dataclass
class Receipt:
    receipt_id: str
    text: str
    verify_code: str  # first 10 hex chars of the audit head hash at commit time
    issued_at: float
    sent_via: str = "sms (mock)"
    voided_at: Optional[float] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "receipt_id": self.receipt_id, "text": self.text, "verify_code": self.verify_code,
            "issued_at": self.issued_at, "sent_via": self.sent_via, "voided_at": self.voided_at,
        }


@dataclass
class VersionRecord:
    version: int
    values: SaleValues
    flags: list[Flag]
    at: float
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": self.version, "values": self.values.to_dict(),
            "flags": [f.to_dict() for f in self.flags], "at": self.at, "reason": self.reason,
        }


@dataclass
class Sale:
    sale_id: str
    operator_id: str
    protocol: Protocol
    created_at: float
    state: SaleState
    version: int
    values: SaleValues
    scale_kg: Optional[Decimal]
    flags: list[Flag]
    history: list[VersionRecord] = field(default_factory=list)
    confirmations: dict[Party, Confirmation] = field(default_factory=dict)  # current version only
    rejections: int = 0
    first_readback_at: Optional[float] = None  # first read-back of any version
    readback_started_at: Optional[float] = None  # read-back of the current version
    first_confirmation_at: Optional[float] = None  # current version
    both_confirmed_at: Optional[float] = None  # current version
    approval: Optional[Approval] = None
    receipt: Optional[Receipt] = None
    committed_at: Optional[float] = None
    commit_reason: str = ""
    undo_deadline: Optional[float] = None
    terminal_at: Optional[float] = None
    terminal_note: str = ""

    # ---------------------------------------------------------------- derived
    @property
    def amount(self) -> Decimal:
        return self.values.amount

    @property
    def open_clarify(self) -> list[Flag]:
        return [f for f in self.flags if f.severity is Severity.CLARIFY]

    @property
    def open_approval(self) -> list[Flag]:
        return [f for f in self.flags if f.severity is Severity.APPROVAL]

    @property
    def waiting_for(self) -> list[str]:
        if self.state is not SaleState.AWAITING_CONFIRMATION or not self.protocol.needs_confirmation:
            return []
        return [p.value for p in (Party.SELLER, Party.OPERATOR) if p not in self.confirmations
                or self.confirmations[p].decision != "confirm"]

    def metrics(self) -> dict[str, Any]:
        """Timing facts for this sale, in seconds. None where an event has not happened."""

        def span(a: Optional[float], b: Optional[float]) -> Optional[float]:
            return None if a is None or b is None else round(b - a, 3)

        confirm_ats = sorted(c.at for c in self.confirmations.values() if c.decision == "confirm")
        confirmation_methods = (
            sorted(c.method for c in self.confirmations.values())
            if len(self.confirmations) >= 2 else None
        )
        return {
            "versions": self.version,
            "corrections": self.version - 1,
            "rejections": self.rejections,
            # Two-party confirmation speed (feedback item c):
            "confirmation_time_s": span(self.readback_started_at, self.both_confirmed_at),
            "confirmation_methods": confirmation_methods,
            "first_confirm_after_readback_s": span(self.readback_started_at, confirm_ats[0] if confirm_ats else None),
            "second_confirm_gap_s": span(confirm_ats[0], confirm_ats[1]) if len(confirm_ats) > 1 else None,
            "total_confirmation_time_s": span(self.first_readback_at, self.both_confirmed_at),
            "approval_wait_s": span(self.approval.requested_at, self.approval.decided_at) if self.approval else None,
            "time_to_commit_s": span(self.created_at, self.committed_at),
        }

    def to_dict(self, now: float, readback: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        remaining = None
        if self.undo_deadline is not None and self.state is SaleState.COMMITTED:
            remaining = max(0.0, round(self.undo_deadline - now, 3))
        return {
            "sale_id": self.sale_id,
            "version": self.version,
            "state": self.state.value,
            "protocol": self.protocol.value,
            "operator_id": self.operator_id,
            "values": self.values.to_dict(),
            "display": self.values.display(),
            "amount_display": inr(self.amount),
            "scale_kg": dstr(self.scale_kg),
            "scale_display": None if self.scale_kg is None else f"{format_indian(self.scale_kg)} kg",
            "flags": [f.to_dict() for f in self.flags],
            "waiting_for": self.waiting_for,
            "confirmations": {p.value: c.to_dict() for p, c in self.confirmations.items()},
            "approval": self.approval.to_dict() if self.approval else None,
            "receipt": self.receipt.to_dict() if self.receipt else None,
            "readback": readback,
            "undo_remaining_s": remaining,
            "created_at": self.created_at,
            "readback_started_at": self.readback_started_at,
            "both_confirmed_at": self.both_confirmed_at,
            "committed_at": self.committed_at,
            "commit_reason": self.commit_reason,
            "terminal_note": self.terminal_note,
            "metrics": self.metrics(),
            "history": [h.to_dict() for h in self.history],
        }


@dataclass
class EngineResult:
    """What an engine operation returns. `status` is machine-readable; `message` tells the caller what to do."""

    status: str
    message: str = ""
    retryable: bool = False
    next_step: str = ""
    sale: Optional[Sale] = None
    extra: dict[str, Any] = field(default_factory=dict)
    sale_dict: Optional[dict[str, Any]] = None  # full snapshot, filled in by the engine
    readback: Optional[dict[str, Any]] = None

    OK_STATUSES = frozenset({"ok", "unchanged", "already_done"})

    @property
    def ok(self) -> bool:
        return self.status in self.OK_STATUSES

    def for_model(self) -> dict[str, Any]:
        """Compact result for the voice model: only what it needs to decide what to say or do next."""
        out: dict[str, Any] = {
            "status": self.status,
            "retryable": self.retryable,
            "message": self.message,
            "suggested_next_step": self.next_step,
        }
        if self.sale is not None:
            s = self.sale
            out.update({
                "sale_id": s.sale_id,
                "version": s.version,
                "state": s.state.value,
                "recorded": s.values.to_dict(),
                "flags": [f.to_dict() for f in s.flags],
            })
            if s.waiting_for:
                out["waiting_for"] = s.waiting_for
            if s.receipt is not None and s.state is SaleState.COMMITTED:
                out["receipt_id"] = s.receipt.receipt_id
        if self.readback is not None:
            say = self.readback["say"]
            out["readback"] = {  # a script per language, ready to speak; the digit script only if someone asks for it
                "say_in_hindi": say["hindi"], "say_in_punjabi": say["punjabi"], "say_in_english": say["english"],
                "digit_by_digit_only_if_asked": self.readback["digits"],
            }
        out.update(self.extra)
        return out

    def for_api(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "status": self.status, "ok": self.ok, "message": self.message,
            "retryable": self.retryable, "suggested_next_step": self.next_step,
        }
        if self.sale_dict is not None:
            d["sale"] = self.sale_dict
        d.update(self.extra)
        return d


# ---------------------------------------------------------------------- exact (de)serialisation for persistence
def flag_from_dict(d: dict[str, Any]) -> Flag:
    return Flag(FlagCode(d["code"]), Severity(d["severity"]), d["message"], d.get("impact_inr"))


def values_from_dict(d: dict[str, Any]) -> SaleValues:
    return SaleValues(d["crop"], d["seller_name"], Decimal(d["total_kg"]), Decimal(d["moisture_pct"]), Decimal(d["rate_per_quintal"]))


def sale_to_state(s: "Sale") -> dict[str, Any]:
    """Everything needed to rebuild a sale, JSON-safe and exact (Decimals as text, timestamps as floats)."""
    return {
        "sale_id": s.sale_id, "operator_id": s.operator_id, "protocol": s.protocol.value, "created_at": s.created_at,
        "state": s.state.value, "version": s.version, "values": s.values.to_dict(), "scale_kg": dstr(s.scale_kg),
        "flags": [f.to_dict() for f in s.flags], "history": [h.to_dict() for h in s.history],
        "confirmations": {p.value: c.to_dict() for p, c in s.confirmations.items()}, "rejections": s.rejections,
        "first_readback_at": s.first_readback_at, "readback_started_at": s.readback_started_at,
        "first_confirmation_at": s.first_confirmation_at, "both_confirmed_at": s.both_confirmed_at,
        "approval": s.approval.to_dict() if s.approval else None, "receipt": s.receipt.to_dict() if s.receipt else None,
        "committed_at": s.committed_at, "commit_reason": s.commit_reason, "undo_deadline": s.undo_deadline,
        "terminal_at": s.terminal_at, "terminal_note": s.terminal_note,
    }


def sale_from_state(d: dict[str, Any]) -> "Sale":
    approval = None
    if d.get("approval"):
        a = d["approval"]
        approval = Approval(a["approval_id"], a["sale_id"], a["version"], [flag_from_dict(f) for f in a["flags"]], a["requested_at"],
                            a["status"], a.get("decided_by"), a.get("decided_at"), a.get("note", ""), a.get("source", ""))
    receipt = None
    if d.get("receipt"):
        r = d["receipt"]
        receipt = Receipt(r["receipt_id"], r["text"], r["verify_code"], r["issued_at"], r.get("sent_via", "sms (mock)"), r.get("voided_at"))
    return Sale(
        sale_id=d["sale_id"], operator_id=d["operator_id"], protocol=Protocol(d["protocol"]), created_at=d["created_at"],
        state=SaleState(d["state"]), version=d["version"], values=values_from_dict(d["values"]),
        scale_kg=Decimal(d["scale_kg"]) if d.get("scale_kg") is not None else None,
        flags=[flag_from_dict(f) for f in d["flags"]],
        history=[VersionRecord(h["version"], values_from_dict(h["values"]), [flag_from_dict(f) for f in h["flags"]], h["at"], h["reason"])
                 for h in d["history"]],
        confirmations={Party(p): Confirmation(Party(c["party"]), c["version"], c["decision"], c["method"], c["at"], c.get("evidence", ""))
                       for p, c in d["confirmations"].items()},
        rejections=d.get("rejections", 0), first_readback_at=d.get("first_readback_at"), readback_started_at=d.get("readback_started_at"),
        first_confirmation_at=d.get("first_confirmation_at"), both_confirmed_at=d.get("both_confirmed_at"),
        approval=approval, receipt=receipt, committed_at=d.get("committed_at"), commit_reason=d.get("commit_reason", ""),
        undo_deadline=d.get("undo_deadline"), terminal_at=d.get("terminal_at"), terminal_note=d.get("terminal_note", ""),
    )
