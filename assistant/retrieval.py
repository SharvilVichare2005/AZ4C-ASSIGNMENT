"""Keyword retrieval (BM25 + synonyms) over handbook sections, and the "is it covered?" coverage score."""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from .handbook import Section, Unit
from .text import expand, tokens, words

K1, B = 1.4, 0.75
TITLE_WEIGHT = 3          # a heading word counts like three body words: headings name the topic
UNIT_WEIGHT = 0.7         # how much the best matching sentence adds to the section score
UNSEEN_BOOST = 1.25       # a question word the handbook never uses (gym, parking) counts extra: it is probably the topic
DAY_NAME_WEIGHT = 0.35    # "Friday" is a modifier ("work from home on Friday"), rarely the topic
DAY_STEMS = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}


@dataclass
class Hit:
    section: Section
    score: float
    coverage: float       # 0..1: share of the question's topic words (by importance) found in this section
    n_groups: int = 0     # how many topic words the question has
    title_hit: bool = False   # does a topic word of the question appear in the section's heading?


class Index:
    """BM25 over sections. Superseded sections (Appendix A) are left out, so they can never be an answer."""

    def __init__(self, sections: list[Section]):
        self.sections = [s for s in sections if not s.superseded]
        self.docs = [self._doc_tokens(s) for s in self.sections]
        self.counts = [Counter(d) for d in self.docs]
        self.avg_len = sum(len(d) for d in self.docs) / max(1, len(self.docs))
        df = Counter(t for c in self.counts for t in c)
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.max_idf = math.log(1 + (n + 0.5) / 0.5)

    @staticmethod
    def _doc_tokens(section: Section) -> list[str]:
        return tokens(section.title) * TITLE_WEIGHT + tokens(section.chapter) + tokens(section.body)

    def _group_weight(self, group: set[str]) -> float:
        known = [self.idf[t] for t in group if t in self.idf]
        weight = max(known) if known else self.max_idf * UNSEEN_BOOST   # a word the handbook never uses: very important
        return weight * (DAY_NAME_WEIGHT if group & DAY_STEMS else 1.0)

    def _bm25(self, i: int, groups: dict[str, set[str]]) -> float:
        count, length, total = self.counts[i], len(self.docs[i]), 0.0
        for group in groups.values():
            best = 0.0
            for t in group:
                tf = count.get(t, 0)
                if tf:
                    best = max(best, self.idf[t] * tf * (K1 + 1) / (tf + K1 * (1 - B + B * length / self.avg_len)))
            total += best * (DAY_NAME_WEIGHT if group & DAY_STEMS else 1.0)
        return total

    def unit_match(self, unit: Unit, groups: dict[str, set[str]]) -> float:
        """Importance-weighted share of the question's words that this unit contains."""
        have = set(tokens(unit.text))
        return self._covered(have, groups)

    def _covered(self, have: set[str], groups: dict[str, set[str]]) -> float:
        total = sum(self._group_weight(g) for g in groups.values())
        hit = sum(self._group_weight(g) for g in groups.values() if g & have)
        return hit / total if total else 0.0

    def search(self, question: str, k: int = 5) -> list[Hit]:
        groups = expand(words(question))
        if not groups:
            return []
        hits = []
        for i, section in enumerate(self.sections):
            best_unit = max((self.unit_match(u, groups) for u in section.units), default=0.0)
            score = self._bm25(i, groups) + UNIT_WEIGHT * best_unit * self.max_idf
            title = set(tokens(section.title))
            hits.append(Hit(section, score, self._covered(set(self.counts[i]), groups), len(groups),
                            any(g & title for g in groups.values())))
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:k]
