"""Cost meter for a voice session, from measured audio seconds and the published Gemini 3.8 Live audio prices.

Prices are from the Gemini API pricing page (1 Dec 2026): audio USD 3 in and 12 out per million tokens, text USD 0.75 in and 4.50 out.
The page says output pricing INCLUDES thinking tokens; the meter cannot see those, so the real figure can be higher than "high" if the
model thinks a lot (check `thoughts_token_count` in the usage lines, Day 1 step 7).

Two estimates, because billing details cannot be verified offline:
  low  = every audio second billed once (no context re-billing)
  high = the whole conversation so far is billed as input again on every model turn (Google's docs say context is
         re-billed per turn; implicit caching, if any, would bring the real figure below this)
Reconcile both against the Cloud Billing / AI Studio usage page on Day 1 and report which one tracked reality.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .config import Pricing


@dataclass
class CostMeter:
    pricing: Pricing = field(default_factory=Pricing)
    prompt_tokens: int = 0  # system instruction + tool declarations, priced as text input
    _turns: list[tuple[float, float]] = field(default_factory=list)
    _cur_in: float = 0.0
    _cur_out: float = 0.0

    def add_input(self, seconds: float) -> None:
        self._cur_in += max(0.0, seconds)

    def add_output(self, seconds: float) -> None:
        self._cur_out += max(0.0, seconds)

    def end_turn(self) -> None:
        if self._cur_in or self._cur_out:
            self._turns.append((self._cur_in, self._cur_out))
        self._cur_in = self._cur_out = 0.0

    @property
    def input_seconds(self) -> float:
        return sum(i for i, _ in self._turns) + self._cur_in

    @property
    def output_seconds(self) -> float:
        return sum(o for _, o in self._turns) + self._cur_out

    def estimate(self) -> dict[str, Any]:
        p = self.pricing
        turns = list(self._turns) + ([(self._cur_in, self._cur_out)] if (self._cur_in or self._cur_out) else [])
        tps = p.tokens_per_audio_second
        in_tok = sum(i for i, _ in turns) * tps
        out_tok = sum(o for _, o in turns) * tps
        low = in_tok * p.audio_in_usd_per_m / 1e6 + self.prompt_tokens * p.text_in_usd_per_m / 1e6 + out_tok * p.audio_out_usd_per_m / 1e6
        ctx = 0.0
        billed_audio_in = 0.0
        billed_prompt = 0.0
        for i, o in turns:
            billed_audio_in += ctx + i * tps  # earlier audio, in and out, is billed again as input on every turn
            billed_prompt += self.prompt_tokens
            ctx += (i + o) * tps
        high = billed_audio_in * p.audio_in_usd_per_m / 1e6 + billed_prompt * p.text_in_usd_per_m / 1e6 + out_tok * p.audio_out_usd_per_m / 1e6
        return {
            "input_seconds": round(self.input_seconds, 2), "output_seconds": round(self.output_seconds, 2), "turns": len(turns),
            "usd_low": round(low, 5), "usd_high": round(high, 5),
            "inr_low": round(low * p.inr_per_usd, 3), "inr_high": round(high * p.inr_per_usd, 3),
            "assumed_inr_per_usd": p.inr_per_usd,
        }
