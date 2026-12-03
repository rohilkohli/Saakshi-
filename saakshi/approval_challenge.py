"""Typed confirmation for supervisor decisions that arrive through a chat agent.

Why it exists. The supervisor agent is a language model, and some text it reads (a seller's name, a note) is untrusted input
that can try to steer it. A tool call that commits money must therefore need something the model cannot produce by itself: a
short code that the SERVER makes up, that the model can only show to the supervisor, and that the supervisor must type back
in their own message. The agent passes along the platform's copy of that message (the model has no parameter to write it), and
the server checks it against the open challenge. Only the supervisor's own typing can complete a decision.

This module is the text handling only. It is pure, so the matching rules are tested without a server. The rules:

* Step one ("start") needs the supervisor's message to name the sale and to say approve or deny, and not to say both or to
  contain a negation. Anything unclear is refused and the supervisor is asked to restate. That is a convenience and a second
  line of defence: step one decides nothing.
* Step two ("confirm") needs the exact phrase, for example ``APPROVE SK-0007 4821``. Case, extra spaces, commas, other dash
  characters and Devanagari or Gurmukhi digits are accepted; a different code, sale or action is not.

The word lists for Hindi and Punjabi are a starting point written without a native-speaker review. They only decide whether step
one is understood; the code check in step two does not depend on them.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Optional

APPROVE, DENY = "approve", "deny"
ACTIONS = (APPROVE, DENY)
PHRASE_WORD = {APPROVE: "APPROVE", DENY: "DENY"}
CODE_DIGITS = 4

_DASHES = {ord(c): "-" for c in "‐‑‒–—―−﹘﹣－"}


def normalise(text: str) -> str:
    """Case-folded, one space between words, ASCII digits whatever script the digits were typed in, one kind of dash."""
    out = []
    for ch in unicodedata.normalize("NFKC", text or "").casefold():
        if unicodedata.category(ch) == "Nd":
            d = unicodedata.digit(ch, None)
            out.append(str(d) if d is not None else ch)
        else:
            out.append(ch)
    return " ".join("".join(out).translate(_DASHES).split())


def tokens(text: str) -> list[str]:
    """Words of the normalised text. A word is a run of letters, combining marks and digits, so Devanagari and Gurmukhi vowel signs
    do not split a word (Python's \\w would split them)."""
    out: list[str] = []
    cur: list[str] = []
    for ch in normalise(text):
        if unicodedata.category(ch)[0] in "LMN":
            cur.append(ch)
        elif cur:
            out.append("".join(cur))
            cur = []
    if cur:
        out.append("".join(cur))
    return out


def _words(*items: str) -> frozenset[str]:
    return frozenset(normalise(w) for w in items)


# Starting points, not a finished list. Extend after real supervisor sessions. A word that is missing only means step one asks the
# supervisor to say "approve SK-0007" or "deny SK-0007".
APPROVE_WORDS = _words(
    "approve", "approved", "approving", "accept", "accepted", "allow", "allowed", "ok", "okay", "yes",
    "manzoor", "manjoor", "manzur", "manzoori", "haan", "han", "theek", "thik",
    "मंज़ूर", "मंजूर", "मंज़ूरी", "मंजूरी", "स्वीकार", "ठीक", "हाँ", "हां",
    "ਮਨਜ਼ੂਰ", "ਮਨਜੂਰ", "ਮਨਜ਼ੂਰੀ", "ਠੀਕ", "ਹਾਂ",
)
DENY_WORDS = _words(
    "deny", "denied", "denying", "reject", "rejected", "refuse", "refused", "decline", "declined", "no",
    "nahi", "nahin", "namanzoor", "namanjoor",
    "नामंज़ूर", "नामंजूर", "अस्वीकार", "नहीं", "नही", "मना",
    "ਨਾਮਨਜ਼ੂਰ", "ਨਾਮਨਜੂਰ", "ਰੱਦ", "ਨਹੀਂ", "ਨਹੀ", "ਮਨ੍ਹਾ",
)
# A negation turns "approve" into its opposite, so a message that has one is never taken as a clear approve or deny. The lone "t" is
# what is left of every English "n't" once the apostrophe splits the word.
NEGATION_WORDS = _words("not", "dont", "don", "doesn", "didn", "never", "cannot", "cant", "t", "mat", "मत")


def intents(text: str) -> frozenset[str]:
    """Which of approve / deny the message talks about. Negation words count as deny-side words, so "do not approve" shows both."""
    found: set[str] = set()
    for w in tokens(text):
        if w in APPROVE_WORDS:
            found.add(APPROVE)
        if w in DENY_WORDS or w in NEGATION_WORDS:
            found.add(DENY)
    return frozenset(found)


def _id_regex(sale_id: str) -> str:
    """SK-0007 matches 'SK-0007', 'sk 7', 'SK7' and the same with other dash characters, and not 'SK-00071' or 'task-7'."""
    m = re.fullmatch(r"\s*([A-Za-z]+)[-_ ]*0*(\d+)\s*", sale_id or "")
    if m is None:
        return re.escape(normalise(sale_id))
    return rf"(?<![a-z0-9]){re.escape(m.group(1).casefold())}[ \-_]*0*{int(m.group(2))}(?!\d)"


def names_sale(text: str, sale_id: str) -> bool:
    return re.search(_id_regex(sale_id), normalise(text)) is not None


def phrase(action: str, sale_id: str, code: str) -> str:
    return f"{PHRASE_WORD[action]} {sale_id.strip().upper()} {code}"


def phrase_in(text: str, action: str, sale_id: str, code: str) -> bool:
    """True when the message contains the exact phrase for this action, sale and code (and the code is not a prefix of a longer number)."""
    rx = rf"(?<![a-z0-9]){PHRASE_WORD[action].casefold()}[\s,:;\-]*{_id_regex(sale_id)}[\s,:;\-]*{re.escape(code)}(?!\d)"
    return re.search(rx, normalise(text)) is not None


def looks_like_an_attempt(text: str, sale_id: str) -> bool:
    """A message that names the sale and holds a four-digit number is someone trying to type the code (and perhaps getting it wrong).
    Anything else is not counted against the tries."""
    n = normalise(text)
    rest = re.sub(_id_regex(sale_id), " ", n)  # the sale number "0007" is itself four digits: take it out first
    return rest != n and re.search(rf"(?<!\d)\d{{{CODE_DIGITS}}}(?!\d)", rest) is not None


def check_request(text: str, action: str, sale_id: str) -> Optional[str]:
    """None when the supervisor's message is a clear request for this action on this sale; otherwise why not, in words for them."""
    if action not in ACTIONS:
        return "The action must be approve or deny."
    ask = f"say '{action} {sale_id}'"
    if not names_sale(text, sale_id):
        return f"Your message does not name {sale_id}. Please {ask}."
    said = intents(text)
    if not said:
        return f"Your message does not say whether to approve or deny {sale_id}. Please {ask}."
    if said != {action}:
        return f"I cannot tell from your message whether you want to approve or deny {sale_id}. Please {ask}, with one sale per message."
    return None
