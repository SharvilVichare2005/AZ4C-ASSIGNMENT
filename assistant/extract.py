"""Pull the answer out of a section without a model: pick the sentences, list items or table rows that match the question."""
from __future__ import annotations

import re

from .handbook import Section, Unit
from .retrieval import Index
from .text import expand, tokens, words

MAX_CHARS = 780
PROCESS = re.compile(r"\b(how (do|to|can|should)|steps?|process|procedure|who|where|why|which|what happens|explain)\b", re.I)
AMOUNT = re.compile(r"\b(amount|how much|sum insured|cost|limit|rate)\b", re.I)
NUMBER_BONUS = 0.25       # a number-asking question prefers sentences that contain a number
EXAMPLE_PENALTY = 0.12    # "Example: ..." repeats the rule with sample numbers; the rule itself is a better answer
KEEP_RATIO = 0.8          # a second unit is added only when it matches almost as well as the best one


def _score(unit: Unit, groups: dict, index: Index, quantity: bool, want_example: bool) -> float:
    score = index.unit_match(unit, groups)
    if quantity and re.search(r"\d", unit.text):
        score += NUMBER_BONUS
    if unit.text.lower().startswith(("example", "how to")) and not want_example:
        score -= EXAMPLE_PENALTY
    return score


def _render_row(unit: Unit, groups: dict) -> str:
    """'G2 - Daily allowance: ₹850; Hotel limit per night: ₹4,500', narrowed to the columns the question names."""
    pairs = list(zip(unit.headers[1:], unit.cells[1:]))
    wanted = [(h, c) for h, c in pairs if set(tokens(h)) & set().union(*groups.values())] if groups else []
    chosen = wanted or pairs
    body = "; ".join(f"{h}: {c}" for h, c in chosen)
    return f"{unit.cells[0]} - {body}" if body else unit.cells[0]


def _row_matches_question(unit: Unit, groups: dict, index: Index) -> bool:
    label = set(tokens(unit.cells[0]))
    return bool(label & set().union(*groups.values())) or index.unit_match(unit, groups) > 0.5


def wants_number(question: str) -> bool:
    """Most HR questions ask for a number, a limit or a date; "how do I..." questions ask for steps."""
    return not PROCESS.search(question)


def best_units(section: Section, question: str, index: Index) -> list[Unit]:
    """The one to three units of the section that answer the question, in section order."""
    groups = expand(words(question))
    quantity = wants_number(question)
    want_example = "example" in question.lower() or "how do i" in question.lower() or "how to" in question.lower()
    scored = [(_score(u, groups, index, quantity, want_example), -i, u) for i, u in enumerate(section.units)]
    if not scored:
        return []
    top = max(scored, key=lambda t: (t[0], t[1]))[0]
    chosen = [(i, u) for i, (s, _, u) in enumerate(scored) if s >= top * KEEP_RATIO and s > 0]
    row_top = max((s for s, _, u in scored if u.kind == "row"), default=0.0)
    chosen = [(i, u) for i, u in chosen if u.kind != "row" or scored[i][0] >= row_top - 0.02]   # only the named row
    rows = [(i, u) for i, u in enumerate(section.units) if u.kind == "row"]
    # A complete status phrase can be more specific than a grade shared by
    # multiple policies, as in "G1 on probation".
    named_status = [
        u for _, u in rows
        if len(u.cells[0].split()) > 1
        and re.search(r"\b" + re.escape(u.cells[0]) + r"\b", question, re.I)
    ]
    if named_status:
        return named_status[:4]
    if rows and any(u.kind == "row" for _, u in chosen) and not any(_row_matches_question(u, groups, index) for _, u in rows):
        chosen = sorted(set(chosen) | set(rows), key=lambda t: t[0])      # no row is named: show the whole table
    if AMOUNT.search(question) and not any(re.search(r"\d", u.text) for _, u in chosen):
        numeric = [(scored[i][0], i, u) for i, u in enumerate(section.units) if re.search(r"\d", u.text)]
        if numeric:                                   # the question asks "how much" but we picked only words
            _, i, u = max(numeric, key=lambda t: t[0])
            chosen.append((i, u))
    chosen.sort(key=lambda t: t[0])
    return [u for _, u in chosen][:4]


def extract_answer(section: Section, question: str, index: Index) -> str:
    """A short plain answer made only of text from the section."""
    groups = expand(words(question))
    pieces = []
    for unit in best_units(section, question, index):
        text = _render_row(unit, groups) if unit.kind == "row" else unit.text
        pieces.append(text.rstrip(".") + ".")
    answer = " ".join(pieces)
    return answer if len(answer) <= MAX_CHARS else answer[: MAX_CHARS].rsplit(" ", 1)[0] + "..."
