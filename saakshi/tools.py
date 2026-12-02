"""The tools the voice model can call, and the dispatcher that runs them against the engine.

Design rules (from docs/BUILD_RESEARCH.md): few tools, each does one thing; every result carries
status, retryable, message and suggested_next_step so the model never has to guess; arithmetic
and rules live in the engine, never in the model.
"""
from __future__ import annotations

import time
from typing import Any, Callable, Mapping, Optional

from .engine import SaleEngine
from .models import EngineResult, Protocol

PARTY_SYNONYMS = {
    "farmer": "seller", "customer": "seller", "kisan": "seller", "vendor": "seller",
    "staff": "operator", "weighman": "operator", "clerk": "operator", "buyer": "operator",
}
KNOWN_ARGS = {
    "propose_receipt": {"seller_name", "crop", "quintals", "extra_kg", "tonnes", "total_kg", "moisture_pct", "rate_per_quintal"},
    "correct_receipt": {"sale_id", "seller_name", "crop", "quintals", "extra_kg", "tonnes", "total_kg",
                        "moisture_pct", "rate_per_quintal", "reason"},
    "record_confirmation": {"sale_id", "party", "decision", "version", "evidence"},
    "cancel_receipt": {"sale_id", "reason"},
    "undo_receipt": {"sale_id", "reason"},
    "get_receipt_status": {"sale_id"},
}


def _num(desc: str) -> dict[str, Any]:
    return {"type": "NUMBER", "description": desc}


def build_declarations(crops: list[str], protocol: Protocol | str = Protocol.CLOSED_LOOP,
                       behavior: Optional[str] = "BLOCKING") -> list[dict[str, Any]]:
    """Function declarations for the Live API, as plain dicts (SDK-validated in tests)."""
    proto = Protocol(protocol)
    weight_props = {
        "quintals": _num("Whole quintals exactly as spoken, e.g. 52 for '52 quintal 40 kilo'."),
        "extra_kg": _num("Extra kilograms exactly as spoken, e.g. 40 for '52 quintal 40 kilo'. Use 0 if none."),
        "tonnes": _num("Tonnes, only if the speaker used tonnes."),
        "total_kg": _num("Total kilograms, only if the speaker gave kilograms alone (e.g. '5240 kilo'). "
                         "Do not combine with quintals, extra_kg or tonnes."),
    }
    sale_id = {"type": "STRING", "description": "Optional. Leave out to use the sale in progress."}
    decls: list[dict[str, Any]] = [
        {
            "name": "propose_receipt",
            "description": (
                "Record a new grain sale as a draft and get the read-back text. Call it ONCE, only after the operator "
                "has given ALL of: seller name, weight, moisture and rate. The system does all arithmetic (the amount) "
                "and all rule checks; never calculate anything yourself. Pass numbers exactly as spoken. Leave out any "
                "field you have not heard: never put 0 or a guess in it. The tool then says what is missing; ask for that."),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "seller_name": {"type": "STRING", "description": "Seller's name, in Latin letters, as spoken."},
                    "crop": {"type": "STRING", "enum": crops, "description": "Crop. Defaults to wheat if not said."},
                    **weight_props,
                    "moisture_pct": _num("Moisture (nami) in percent, e.g. 11. Leave out if not said; never 0 as a placeholder."),
                    "rate_per_quintal": _num("Rate (bhav) in rupees per quintal, e.g. 2585. Leave out if not said; never 0 as a placeholder."),
                },
                # No "required" list on purpose: with one, a model that has not heard a value fills it with 0 to satisfy the schema
                # (seen on the first live test). The engine reports exactly what is missing instead.
            },
        },
        {
            "name": "correct_receipt",
            "description": (
                "Change values of the open sale when someone corrects something (e.g. 'no, the rate is 2600'). "
                "Pass ONLY the values that changed, except weight: if weight changes, pass the full weight again "
                "(quintals and extra_kg). This starts a new version, so earlier confirmations no longer count."),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "sale_id": sale_id,
                    "seller_name": {"type": "STRING", "description": "Only if the name changed."},
                    "crop": {"type": "STRING", "enum": crops},
                    **weight_props,
                    "moisture_pct": _num("Only if moisture changed."),
                    "rate_per_quintal": _num("Only if the rate changed."),
                    "reason": {"type": "STRING", "description": "Who corrected what, in a few words."},
                },
            },
        },
    ]
    if proto.needs_confirmation:
        decls.append({
            "name": "record_confirmation",
            "description": (
                "Record that the SELLER or the OPERATOR agreed (or refused) after you read the receipt back. Call it once "
                "per party, only after THAT party clearly says yes (haan, theek hai, sahi hai, ji, ਹਾਂ ਜੀ, ਠੀਕ ਹੈ, confirm). "
                "Never infer a confirmation from silence, noise, side talk, or the other party's answer. "
                "Pass the version number you just read back."),
            "parameters": {
                "type": "OBJECT",
                "properties": {
                    "sale_id": sale_id,
                    "party": {"type": "STRING", "enum": ["seller", "operator"], "description": "Who just answered."},
                    "decision": {"type": "STRING", "enum": ["confirm", "reject"], "description": "confirm for yes, reject for no."},
                    "version": {"type": "INTEGER", "description": "The version number of the read-back they answered."},
                    "evidence": {"type": "STRING", "description": "The exact words you heard, a few words."},
                },
                "required": ["party", "decision", "version"],
            },
        })
    decls += [
        {
            "name": "cancel_receipt",
            "description": "Drop the sale in progress when the sale is called off. Nothing is recorded.",
            "parameters": {"type": "OBJECT", "properties": {"sale_id": sale_id,
                                                            "reason": {"type": "STRING", "description": "Why, in a few words."}}},
        },
        {
            "name": "undo_receipt",
            "description": ("Undo the most recently committed receipt. Only works for a short time after commit; "
                            "the result says if the window has closed."),
            "parameters": {"type": "OBJECT", "properties": {"sale_id": sale_id,
                                                            "reason": {"type": "STRING", "description": "Why, in a few words."}}},
        },
        {
            "name": "get_receipt_status",
            "description": ("Read the authoritative state of the current sale. Call it when unsure what is confirmed, "
                            "after you were interrupted, or before you say a receipt is saved."),
            "parameters": {"type": "OBJECT", "properties": {"sale_id": sale_id}},
        },
    ]
    if behavior:
        for d in decls:
            d["behavior"] = behavior
    return decls


class ToolDispatcher:
    """Runs one tool call against the engine and returns the compact result for the model."""

    def __init__(self, engine: SaleEngine, *, log_calls: bool = True,
                 on_result: Optional[Callable[[str, dict[str, Any], EngineResult, float], None]] = None) -> None:
        self.engine = engine
        self.log_calls = log_calls
        self.on_result = on_result

    def declarations(self, behavior: Optional[str] = "BLOCKING") -> list[dict[str, Any]]:
        return build_declarations(self.engine.settings.crops, self.engine.protocol, behavior)

    @property
    def tool_names(self) -> list[str]:
        return [d["name"] for d in self.declarations(None)]

    def call(self, name: str, args: Optional[Mapping[str, Any]] = None, *, call_id: Optional[str] = None) -> dict[str, Any]:
        return self.call_full(name, args, call_id=call_id).for_model()

    def call_full(self, name: str, args: Optional[Mapping[str, Any]] = None, *,
                  call_id: Optional[str] = None) -> EngineResult:
        args = dict(args or {})
        t0 = time.perf_counter()
        if self.log_calls:
            self.engine.audit.append("tool_call", actor="agent", data={"name": name, "args": args, "call_id": call_id})
        try:
            result = self._run(name, args)
        except Exception as exc:  # never let a bug reach the speaker as silence or a false "done"
            self.engine.audit.append("tool_error", actor="engine", data={"name": name, "error": repr(exc)})
            result = EngineResult("error", "The system had a problem. Tell the operator nothing was saved or changed, "
                                  "and ask them to try again.", retryable=False, next_step="apologise_and_stop")
        ignored = sorted(set(args) - KNOWN_ARGS.get(name, set()))
        if ignored:
            result.extra.setdefault("ignored_args", ignored)
        ms = (time.perf_counter() - t0) * 1000.0
        if self.log_calls:
            sale_id = result.sale.sale_id if result.sale else None
            self.engine.audit.append("tool_result", sale_id=sale_id, actor="engine", data={
                "name": name, "call_id": call_id, "status": result.status, "state": result.sale.state.value if result.sale else None,
                "ms": round(ms, 3)})
        if self.on_result:
            try:
                self.on_result(name, args, result, ms)
            except Exception:
                pass
        return result

    # ------------------------------------------------------------------ handlers
    def _run(self, name: str, a: dict[str, Any]) -> EngineResult:
        e = self.engine
        weight = {k: a.get(k) for k in ("quintals", "extra_kg", "tonnes", "total_kg")}
        if name == "propose_receipt":
            return e.propose(seller_name=a.get("seller_name"), crop=a.get("crop"), moisture_pct=a.get("moisture_pct"),
                             rate_per_quintal=a.get("rate_per_quintal"), **weight)
        if name == "correct_receipt":
            return e.correct(a.get("sale_id"), seller_name=a.get("seller_name"), crop=a.get("crop"),
                             moisture_pct=a.get("moisture_pct"), rate_per_quintal=a.get("rate_per_quintal"),
                             reason=str(a.get("reason") or ""), **weight)
        if name == "record_confirmation":
            party = str(a.get("party", "")).strip().lower()
            party = PARTY_SYNONYMS.get(party, party)
            decision = str(a.get("decision") or "confirm").strip().lower()
            decision = {"yes": "confirm", "agree": "confirm", "no": "reject", "refuse": "reject"}.get(decision, decision)
            return e.record_confirmation(a.get("sale_id"), party=party, decision=decision, version=a.get("version"),
                                         method="voice", evidence=a.get("evidence") or "")
        if name == "cancel_receipt":
            return e.cancel(a.get("sale_id"), reason=str(a.get("reason") or ""))
        if name == "undo_receipt":
            return e.undo(a.get("sale_id"), by="operator", reason=str(a.get("reason") or ""))
        if name == "get_receipt_status":
            return e.status(a.get("sale_id"))
        return EngineResult("unknown_tool", f"There is no tool named '{name}'. Use one of: {', '.join(self.tool_names)}.",
                            retryable=False, next_step="use_a_listed_tool")
