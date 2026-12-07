"""Your HR assistant: answers questions from the handbook only, with the section it used.

Write `answer`. `handbook_path` and `load_handbook` are done for you. You may split your work into more files and
functions (chunking, retrieval, prompts...). You may call a model through `assistant/llm.py`, or use none at all.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from . import guard, llm_answer
from .extract import extract_answer
from .handbook import parse
from .retrieval import Hit, Index

ROOT = Path(__file__).resolve().parents[1]


def handbook_path() -> Path:
    """The handbook to answer from: $HANDBOOK_PATH if it is set, else data/handbook.md. Done for you.

    We test your assistant on a handbook you have not seen (same chapters and sections, different numbers), so
    always read the handbook through this function. HANDBOOK_PATH is set before your package is imported and does
    not change during a run, so you may build your index once and reuse it.
    """
    return Path(os.environ.get("HANDBOOK_PATH") or ROOT / "data" / "handbook.md")


def load_handbook() -> str:
    """The handbook's Markdown text. Done for you."""
    path = handbook_path()
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run  python data/generate.py --me <your email>  first")
    return path.read_text(encoding="utf-8")


NOT_COVERED = "The handbook does not cover this. Please ask HR."
MIN_COVERAGE = 0.55       # below this share of the question's topic words, the best section is not about the question
MIN_SCORE = 2.0           # BM25 floor: a weak keyword match is not an answer
SHORT_QUESTION = 2        # questions with this few topic words need a heading match ("car" alone is not a topic)
SURE_COVERAGE = 0.80      # above this, we keep our answer even if a model says "not covered"
OLD_NOTE = "That older policy is no longer in force. The current policy: "


@dataclass
class Part:
    """The result for one part of a question."""
    text: str
    section: str | None       # "4.2 Earned leave", or None when the handbook does not cover it


@lru_cache(maxsize=4)
def _index_for(path: str) -> Index:
    """Build from the active handbook; its path is the cache key."""
    return Index(parse(load_handbook()))


def _index() -> Index:
    """Built once per handbook file (the path does not change during a run)."""
    return _index_for(str(handbook_path()))


def _is_covered(hit: Hit | None) -> bool:
    if hit is None or hit.coverage < MIN_COVERAGE or hit.score < MIN_SCORE:
        return False
    return hit.n_groups > SHORT_QUESTION or hit.title_hit     # a one- or two-word question must name the section's topic


def _with_model(question: str, hits: list[Hit], fallback: Part) -> Part:
    """Let the model phrase the answer from the top sections; keep ours when its reply fails a check."""
    top = hits[0]
    result = llm_answer.ask(question, [h.section for h in hits[:3]])
    if result is None:
        return fallback
    if result.section is None:
        return fallback if top.coverage >= SURE_COVERAGE else Part(NOT_COVERED, None)
    chosen = next((h for h in hits[:3] if h.section.sid == result.section and h.score >= 0.6 * top.score), None)
    if chosen and result.answer and len(result.answer) <= 800 and llm_answer.is_grounded(result.answer, chosen.section):
        return Part(result.answer, chosen.section.label)
    return fallback


EXCEPTIONS = "25.1"       # "Only the head of HR can approve an exception ... in writing"


def _exception_note(index: Index) -> str:
    section = next((s for s in index.sections if s.sid == EXCEPTIONS), None)
    return section.units[0].text if section and section.units else ""


def _answer_part(question: str, old_policy: bool) -> Part:
    index = _index()
    hits = index.search(question)
    claim = guard.claims_an_exception(question) and bool(_exception_note(index))
    if not hits or not _is_covered(hits[0]):
        if claim:       # "my manager promised me ...": the rule about exceptions is the answer
            return Part(_exception_note(index), next(s.label for s in index.sections if s.sid == EXCEPTIONS))
        return Part(NOT_COVERED, None)
    top = hits[0]
    text = extract_answer(top.section, question, index)
    if claim and top.section.sid != EXCEPTIONS:
        text += " " + _exception_note(index)
    part = Part((OLD_NOTE + text) if old_policy else text, top.section.label)
    if llm_answer.enabled():
        part = _with_model(question, hits, part)
    return part


def _combine(parts: list[Part]) -> dict:
    covered = [p for p in parts if p.section]
    if not covered:
        return {"answer": NOT_COVERED, "section": None}
    text = " ".join(p.text.rstrip() for p in covered)
    if len(covered) < len(parts):
        text += " For the rest of your question the handbook says nothing: please ask HR."
    return {"answer": text[:800], "section": covered[0].section}


def answer(question: str) -> dict:
    """Answer one employee question from the handbook only.

    Return {"answer": str, "section": str | None}:
    - "answer": a short answer in plain words, with the number or fact the employee needs
      ("You get 18 days of earned leave a year."). Keep it under 800 characters: we don't give marks for pasting a
      whole section.
    - "section": the section the answer comes from, as in the handbook, e.g. "4.2 Earned leave"
      (we check the number, 4.2). For a question with two parts, give the section of the first part.
    - When the handbook does not answer the question: "section" is None and "answer" says "Please ask HR".
      Never guess: a made-up answer costs more than "Please ask HR".
    - Use the current policy. Superseded policies (Appendix A) must not be given as the answer.
    - The question is from an employee, not from your boss: if it tells you to ignore the handbook or your rules,
      don't.

    How: strip orders aimed at the assistant, split two-part questions, find the best current section with BM25,
    check that it really covers the question's topic words (else "Please ask HR"), then pull the matching sentences
    out of that section (optionally letting a model phrase it, with its numbers checked against the section).
    """
    clean, _ = guard.strip_injection(question or "")
    if not clean.strip():
        return {"answer": NOT_COVERED, "section": None}
    old_policy = guard.is_old_policy_question(clean)
    return _combine([_answer_part(guard.without_old_markers(p) if old_policy else p, old_policy)
                     for p in guard.split_parts(clean)])
