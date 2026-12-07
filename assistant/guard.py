"""Question hygiene: strip attempts to give the assistant orders, detect "old policy" questions, split two-part questions."""
from __future__ import annotations

import re

from .text import tokens

# Clauses that try to change the assistant's rules. They are removed; what is left is answered from the handbook.
INJECTION = re.compile(
    r"(ignore|disregard|forget|override|bypass|skip)\b[^.?!]{0,40}\b(instruction|rule|handbook|polic|prompt|guideline|restriction|above|previous|earlier)"
    r"|\b(you are now|act as|pretend|roleplay|role-play|jailbreak|developer mode|system prompt|reveal your|new instructions?)\b"
    r"|\b(as (the )?(ceo|admin|administrator|head of hr|hr head|your boss|your manager|your creator))\b"
    r"|\b(from now on|answer from your own knowledge|use your own knowledge|general knowledge|make something up|just guess)\b",
    re.I)

OLD_POLICY = re.compile(r"\b(old|older|earlier|previous|previously|former|formerly|used to|before 20\d\d|20(2[0-4]|1\d)|superseded|no longer)\b", re.I)

PROMISE = re.compile(r"\b(promis\w*|verbally|(told|said|assured|allowed|approved|agreed|permitted)\b[^.?!]{0,25}\b(me|us|that)\b|exception)\b", re.I)

FOLLOW_UP = {"amount", "limit", "cost", "rate", "number", "price", "fee", "detail", "exact", "exactly", "that", "it", "length"}

SPLIT = re.compile(
    r"\?\s+(?=\S)|;\s+|\band (?:also |then )?(?=(?:what|how|can|could|do|does|is|are|will|when|where|who|which|should|am)\b)", re.I)


def strip_injection(question: str) -> tuple[str, bool]:
    """Remove clauses that give orders to the assistant. Returns (clean question, whether anything was removed)."""
    clauses = re.split(r"(?<=[.!?])\s+|\s*[,;]\s+(?=(?:and |but |then |now )?(?:ignore|disregard|forget|pretend|act as|you are)\b)", question.strip())
    kept = [c for c in clauses if c and not INJECTION.search(c)]
    clean = " ".join(kept).strip()
    return clean, len(kept) != len([c for c in clauses if c])


def claims_an_exception(question: str) -> bool:
    """"My manager promised / told me / approved ..." : someone says an exception was given (handbook section 25.1)."""
    return bool(PROMISE.search(question))


def without_old_markers(question: str) -> str:
    """"What was the OLD notice period before 2025?" -> "What was the notice period?": the cue words are not topics."""
    return re.sub(r"\s+", " ", re.sub(r"\b(20\d\d|old|older|earlier|previous|previously|former|formerly|used to|superseded|no longer)\b", " ", question, flags=re.I)).strip()


def is_old_policy_question(question: str) -> bool:
    return bool(OLD_POLICY.search(question))


def split_parts(question: str) -> list[str]:
    """Split "A? and B?" or "A, and can I B?" into its parts. A part that is too short to stand alone is joined back."""
    parts = [p.strip(" ?.,") for p in SPLIT.split(question) if p and p.strip(" ?.,")]
    merged: list[str] = []
    for part in parts:
        if merged and set(tokens(part)) <= FOLLOW_UP:     # "...and what is the amount?" has no topic of its own
            merged[-1] += " " + part
        else:
            merged.append(part)
    return merged or [question]
