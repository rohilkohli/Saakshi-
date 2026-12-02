"""Spoken number words in Hindi, Punjabi and English, so test audio has controlled pronunciation.

The tables now live in `saakshi/numwords.py`, because the voice agent's read-back is built from the same words. This module re-exports
them so the evaluation code and its tests keep their imports. The caveat there applies here too: the Hindi and Punjabi tables have NOT
been checked by a native speaker, and the TTS pronunciation of them is unchecked. Before trusting any Punjabi result, have a Punjabi
speaker listen to 15 to 20 of the generated clips (see docs/EVAL_PROTOCOL.md, "Audition the audio").
"""
from __future__ import annotations

from saakshi.numwords import (  # noqa: F401
    EN_DIGITS, EN_ONES, EN_TENS, HI_0_99, PA_0_99, TABLES, UNITS, decimal_words, number_words,
)
