"""Offline stand-ins for the Live API, built from the SDK's own message types.

`OracleModelSession` is NOT an AI. It is a scripted stand-in that follows the same tool protocol as the real agent, so the
evaluation runner, the server and the browser UI can be exercised end to end without an API key. It knows the truth of the
scenario (what the operator is saying) and can be told to mishear chosen fields. Anything measured with it tests plumbing
only and is flagged as such in results.
"""
from __future__ import annotations

import asyncio
import itertools
from contextlib import asynccontextmanager
from typing import Any, Awaitable, Callable, Optional

from google.genai import types

from .audio_util import tone_pcm24


# ---------------------------------------------------------------------- message builders (real SDK types)
def audio_msg(pcm: bytes) -> types.LiveServerMessage:
    return types.LiveServerMessage(server_content=types.LiveServerContent(model_turn=types.Content(
        role="model", parts=[types.Part(inline_data=types.Blob(data=pcm, mime_type="audio/pcm;rate=24000"))])))


def turn_complete_msg(status: str = "IDLE") -> types.LiveServerMessage:
    return types.LiveServerMessage(server_content=types.LiveServerContent(
        turn_complete=True, interaction_status=getattr(types.InteractionStatus, status)))


def interrupted_msg() -> types.LiveServerMessage:
    return types.LiveServerMessage(server_content=types.LiveServerContent(interrupted=True))


def input_tx_msg(text: str, finished: bool = False) -> types.LiveServerMessage:
    return types.LiveServerMessage(server_content=types.LiveServerContent(
        input_transcription=types.Transcription(text=text, finished=finished)))


def output_tx_msg(text: str) -> types.LiveServerMessage:
    return types.LiveServerMessage(server_content=types.LiveServerContent(output_transcription=types.Transcription(text=text)))


def tool_call_msg(name: str, args: dict, call_id: str = "call-1") -> types.LiveServerMessage:
    return types.LiveServerMessage(tool_call=types.LiveServerToolCall(
        function_calls=[types.FunctionCall(id=call_id, name=name, args=args)]))


def cancel_msg(*ids: str) -> types.LiveServerMessage:
    return types.LiveServerMessage(tool_call_cancellation=types.LiveServerToolCallCancellation(ids=list(ids)))


def usage_msg(prompt: int = 100, response: int = 40) -> types.LiveServerMessage:
    return types.LiveServerMessage(usage_metadata=types.UsageMetadata(
        prompt_token_count=prompt, response_token_count=response, total_token_count=prompt + response))


def resumption_msg(handle: str, resumable: bool = True) -> types.LiveServerMessage:
    return types.LiveServerMessage(session_resumption_update=types.LiveServerSessionResumptionUpdate(new_handle=handle, resumable=resumable))


def go_away_msg() -> types.LiveServerMessage:
    return types.LiveServerMessage(go_away=types.LiveServerGoAway(time_left="30s"))


# ---------------------------------------------------------------------- a session that records what it is sent
class FakeLiveSession:
    """Mimics google.genai AsyncSession: receive() yields until a turn_complete message, then returns (as the SDK does)."""

    def __init__(self) -> None:
        self.inbox: asyncio.Queue[Any] = asyncio.Queue()
        self.audio: list[bytes] = []
        self.audio_mimes: list[str] = []
        self.content: list[tuple[Any, bool]] = []
        self.tool_responses: list[list[Any]] = []
        self.stream_ended = False

    def push(self, *msgs: Any) -> None:
        for m in msgs:
            self.inbox.put_nowait(m)

    def fail(self, exc: Exception) -> None:
        self.inbox.put_nowait(exc)

    async def send_realtime_input(self, *, audio: Optional[types.Blob] = None, audio_stream_end: Optional[bool] = None, **_: Any) -> None:
        if audio is not None:
            self.audio.append(audio.data)
            self.audio_mimes.append(audio.mime_type)
        if audio_stream_end:
            self.stream_ended = True

    async def send_client_content(self, *, turns: Any = None, turn_complete: bool = True) -> None:
        self.content.append((turns, turn_complete))

    async def send_tool_response(self, *, function_responses: Any) -> None:
        self.tool_responses.append(list(function_responses))

    async def receive(self):
        while True:
            item = await self.inbox.get()
            if isinstance(item, Exception):
                raise item
            yield item
            sc = getattr(item, "server_content", None)
            if sc is not None and sc.turn_complete:
                return


# ---------------------------------------------------------------------- the scripted stand-in agent
class OracleModelSession(FakeLiveSession):
    """Reacts to `on_clip_finished(label)` (called by the runner/demo, since this stand-in cannot hear) with the same tool
    calls the real agent should make. `mishear` replaces fields in the FIRST proposal, like a recognition error would."""

    def __init__(self, truth: dict[str, Any], *, mishear: Optional[dict[str, Any]] = None, correction_ok: bool = True,
                 latency_s: float = 1.2, sleep: Optional[Callable[[float], Awaitable[None]]] = None) -> None:
        super().__init__()
        self.truth = dict(truth)  # seller_name, quintals, extra_kg, moisture_pct, rate_per_quintal
        self.heard = {**truth, **(mishear or {})}
        self.correction_ok = correction_ok
        self.latency_s = latency_s
        self._sleep = sleep or asyncio.sleep
        self._ids = itertools.count(1)
        self._resp = asyncio.Event()
        self._last: dict[str, Any] = {}
        self._version = 1
        self._tasks: set[asyncio.Task] = set()
        self.labels: list[str] = []

    async def send_tool_response(self, *, function_responses: Any) -> None:
        await super().send_tool_response(function_responses=function_responses)
        self._last = dict(list(function_responses)[0].response)
        self._version = int(self._last.get("version", self._version) or self._version)
        self._resp.set()

    # -- hook used by the runner / demo
    def on_clip_finished(self, label: str) -> None:
        self.labels.append(label)
        t = asyncio.create_task(self._react(label))
        self._tasks.add(t)
        t.add_done_callback(self._tasks.discard)

    async def _tool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        self._resp.clear()
        self.push(tool_call_msg(name, args, f"oracle-{next(self._ids)}"))
        await self._resp.wait()
        return self._last

    def _say(self, text: str, seconds: Optional[float] = None) -> None:
        secs = seconds if seconds is not None else max(1.0, 0.07 * len(text))
        self.push(output_tx_msg(text))
        pcm = tone_pcm24(secs)
        step = 24_000 * 2 // 5  # 200 ms pieces
        for i in range(0, len(pcm), step):
            self.push(audio_msg(pcm[i:i + step]))
        self.push(turn_complete_msg())

    def _args(self, source: dict[str, Any]) -> dict[str, Any]:
        return {"seller_name": source["seller_name"], "quintals": source["quintals"], "extra_kg": source["extra_kg"],
                "moisture_pct": source["moisture_pct"], "rate_per_quintal": source["rate_per_quintal"]}

    async def _react(self, label: str) -> None:
        await self._sleep(self.latency_s)
        if label == "statement":
            r = await self._tool("propose_receipt", self._args(self.heard))
            await self._after_proposal(r)
        elif label in ("seller_yes", "operator_yes", "seller_no"):
            party = "operator" if label == "operator_yes" else "seller"
            if label == "operator_yes" and self._last.get("state") == "committed":  # extra-turn control: just acknowledge
                self._say("Theek hai, noted.", 1.0)
                return
            decision = "reject" if label == "seller_no" else "confirm"
            r = await self._tool("record_confirmation", {"party": party, "decision": decision, "version": self._version,
                                                         "evidence": label})
            self._announce(r, party)
        elif label.startswith("correct_"):
            field = {"correct_weight": ("quintals", "extra_kg"), "correct_rate": ("rate_per_quintal",), "correct_moisture": ("moisture_pct",)}[label]
            args = {k: self.truth[k] for k in field}
            if not self.correction_ok:  # the correction itself is misheard: repeat the old (wrong) values
                args = {k: self.heard[k] for k in field}
            r = await self._tool("correct_receipt", args)
            await self._after_proposal(r)

    async def _after_proposal(self, r: dict[str, Any]) -> None:
        status, state = r.get("status"), r.get("state")
        if status == "needs_clarification":
            self._say("Ek value galat lag rahi hai. Kripya dobara bataiye.")
        elif state == "awaiting_confirmation":
            rb = r.get("readback")  # a script per language; the stand-in "speaks" the Hindi one
            self._say((rb.get("say_in_hindi") if isinstance(rb, dict) else rb) or "Please confirm.")
        elif state == "committed":
            self._say(f"Receipt {r.get('receipt_id', '')} saved. Gaadi ka number note karna hai?")
        elif state == "pending_approval":
            self._say("Supervisor approval ke liye bheja gaya hai. Abhi final nahi hai.")
        else:
            self._say(r.get("message", "Sorry, something went wrong."))

    def _announce(self, r: dict[str, Any], party: str) -> None:
        state = r.get("state")
        if state == "committed":
            self._say(f"Done. Receipt {r.get('receipt_id', '')} saved. Ek minute tak undo ho sakta hai.")
        elif state == "pending_approval":
            self._say("Dono ne confirm kiya. Supervisor approval chahiye, abhi final nahi hai.")
        elif r.get("waiting_for"):
            self._say(f"Ab {r['waiting_for'][0]} confirm karein.", 1.0)
        else:
            self._say(r.get("message", "Theek hai."), 1.0)

    async def aclose(self) -> None:
        for t in list(self._tasks):
            t.cancel()


def oracle_factory(oracle: OracleModelSession):
    """A session_factory(level, handle) that always yields the given stand-in session."""

    def factory(level: int, handle: Optional[str]):
        @asynccontextmanager
        async def cm():
            try:
                yield oracle
            finally:
                await oracle.aclose()
        return cm()

    return factory
