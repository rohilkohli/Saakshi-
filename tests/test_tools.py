import json

import pytest

from saakshi.config import Settings
from saakshi.engine import SaleEngine
from saakshi.models import Protocol, SaleState
from saakshi.prompts import CUSTOM_VOCABULARY, build_system_instruction
from saakshi.tools import ToolDispatcher, build_declarations


@pytest.fixture
def disp(engine):
    return ToolDispatcher(engine)


def test_declarations_validate_against_the_sdk_and_json_roundtrip():
    from google.genai import types
    for proto in Protocol:
        decls = build_declarations(["wheat"], proto)
        json.dumps(decls)
        for d in decls:
            fd = types.FunctionDeclaration.model_validate(d)
            assert fd.name == d["name"] and fd.behavior is types.Behavior.BLOCKING
        types.LiveConnectConfig(response_modalities=["AUDIO"],
                                tools=[types.Tool(function_declarations=[types.FunctionDeclaration.model_validate(d) for d in decls])])


def test_tool_sets_per_protocol():
    names = lambda p: {d["name"] for d in build_declarations(["wheat"], p)}  # noqa: E731
    closed = names(Protocol.CLOSED_LOOP)
    assert "record_confirmation" in closed and len(closed) == 6
    assert "record_confirmation" not in names(Protocol.OPEN_LOOP)
    assert names(Protocol.OPEN_LOOP) == names(Protocol.OPEN_LOOP_EXTRA_TURN) == closed - {"record_confirmation"}


def test_behavior_can_be_omitted():
    assert all("behavior" not in d for d in build_declarations(["wheat"], behavior=None))


def test_required_arguments_match_what_the_engine_demands():
    props = {d["name"]: d for d in build_declarations(["wheat"])}
    assert "required" not in props["propose_receipt"]["parameters"]  # a required list made the live model fill unheard values with 0
    assert props["record_confirmation"]["parameters"]["required"] == ["party", "decision", "version"]
    assert props["propose_receipt"]["parameters"]["properties"]["crop"]["enum"] == ["wheat"]


def test_full_flow_through_the_dispatcher(disp, engine):
    r = disp.call("propose_receipt", {"seller_name": "Gurmeet Singh", "quintals": 52, "extra_kg": 40,
                                      "moisture_pct": 11, "rate_per_quintal": 2585}, call_id="c1")
    assert r["state"] == "awaiting_confirmation" and "two thousand five hundred eighty five" in r["readback"]["say_in_english"] and r["recorded"]["amount"] == "135454"
    r = disp.call("record_confirmation", {"party": "farmer", "decision": "yes", "version": 1.0, "evidence": "haan ji"})
    assert r["status"] == "ok" and r["waiting_for"] == ["operator"]
    r = disp.call("record_confirmation", {"party": "OPERATOR", "version": "1"})
    assert r["state"] == "committed" and r["receipt_id"].endswith("-0001")
    names = [e["event"] for e in engine.audit.entries()]
    assert names.count("tool_call") == 3 and names.count("tool_result") == 3
    assert engine.audit.verify() == (True, None)
    json.dumps(r)


def test_unknown_args_are_reported_and_unknown_tools_refused(disp):
    r = disp.call("get_receipt_status", {"flavour": "mango"})
    assert r["ignored_args"] == ["flavour"]
    u = disp.call("launch_rocket", {})
    assert u["status"] == "unknown_tool" and "propose_receipt" in u["message"]


def test_missing_and_bad_arguments_come_back_as_guidance_not_exceptions(disp):
    assert disp.call("propose_receipt", {"seller_name": "A"})["status"] == "missing_fields"
    assert disp.call("propose_receipt", {"seller_name": "A", "quintals": "many", "moisture_pct": 11,
                                         "rate_per_quintal": 2585})["status"] == "invalid_value"
    assert disp.call("record_confirmation", {"party": "nobody", "version": 1})["status"] == "invalid_value"
    assert disp.call("record_confirmation", {"party": "seller"})["status"] in ("not_found", "already_done")
    assert disp.call("correct_receipt", {})["status"] == "not_found"


def test_internal_errors_never_look_like_success(disp, engine, monkeypatch):
    monkeypatch.setattr(engine, "propose", lambda **k: (_ for _ in ()).throw(RuntimeError("db down")))
    r = disp.call("propose_receipt", {"seller_name": "A", "quintals": 1, "moisture_pct": 11, "rate_per_quintal": 2585})
    assert r["status"] == "error" and "nothing was saved" in r["message"].lower()
    assert any(e["event"] == "tool_error" for e in engine.audit.entries())


def test_on_result_hook_gets_timing(engine):
    seen = []
    d = ToolDispatcher(engine, on_result=lambda n, a, r, ms: seen.append((n, r.status, ms)))
    d.call("get_receipt_status", {})
    assert seen and seen[0][0] == "get_receipt_status" and seen[0][2] >= 0


def test_barge_in_retry_is_safe(disp, engine):
    """A cancelled tool call is retried by the model: no duplicate sale, no double confirmation."""
    args = {"seller_name": "Gurmeet Singh", "quintals": 52, "extra_kg": 40, "moisture_pct": 11, "rate_per_quintal": 2585}
    disp.call("propose_receipt", args)
    again = disp.call("propose_receipt", args)
    assert again["status"] == "unchanged" and len(engine.sale_objects()) == 1
    disp.call("record_confirmation", {"party": "seller", "version": 1})
    assert disp.call("record_confirmation", {"party": "seller", "version": 1})["status"] == "already_done"
    note = engine.status_note()
    assert "awaiting_confirmation" in note and "waiting_for=operator" in note


def test_open_loop_dispatch(clock):
    e = SaleEngine(protocol="open_loop", clock=clock)
    d = ToolDispatcher(e)
    assert "record_confirmation" not in d.tool_names
    r = d.call("propose_receipt", {"seller_name": "A", "quintals": 10, "moisture_pct": 11, "rate_per_quintal": 2600})
    assert r["state"] == "committed" and "Do not read the values back" in r["message"]


def test_prompts_and_vocabulary():
    assert len(CUSTOM_VOCABULARY) <= 100 and len(set(CUSTOM_VOCABULARY)) == len(CUSTOM_VOCABULARY)
    closed = build_system_instruction("closed_loop")
    assert "record_confirmation" in closed and "never do arithmetic" in closed.lower()
    open_ = build_system_instruction("open_loop")
    assert "Do NOT read the values back" in open_ and "record_confirmation" not in open_
    extra = build_system_instruction(Protocol.OPEN_LOOP_EXTRA_TURN)
    assert "vehicle number" in extra and "vehicle number" not in open_
    assert "wheat" in build_system_instruction("closed_loop", Settings())


def test_the_model_is_told_not_to_fill_unheard_values_with_zero():
    from saakshi.prompts import build_system_instruction
    decl = {d["name"]: d for d in build_declarations(["wheat"], "closed_loop")}["propose_receipt"]
    props = decl["parameters"]["properties"]
    assert "never 0" in props["moisture_pct"]["description"] and "never 0" in props["rate_per_quintal"]["description"]
    assert "never put 0 or a guess" in decl["description"]
    assert "Never put 0, a default or a guess" in build_system_instruction("closed_loop")


def test_a_call_that_leaves_values_out_gets_a_precise_list_of_what_is_missing():
    from saakshi.engine import SaleEngine
    d = ToolDispatcher(SaleEngine())
    r = d.call("propose_receipt", {"seller_name": "Aman Kumar", "total_kg": 250})
    assert r["status"] == "missing_fields" and "moisture_pct" in r["message"] and "rate_per_quintal" in r["message"]


def test_the_prompt_asks_for_numbers_said_the_way_people_say_them_everywhere():
    text = build_system_instruction("closed_loop")
    assert "Whenever you say a number aloud" in text and "paanch shunya shunya" in text
    assert "say_in_hindi" in text and "digit_by_digit_only_if_asked" in text
    assert "Whenever you say a number aloud" in build_system_instruction("open_loop")  # the open-loop baseline too
