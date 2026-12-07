"""Numbers for RESEARCH.md: how often does each chunking + retrieval method put the RIGHT section first?

    python tests/compare_retrieval.py [--emails 10]

Methods: A plain BM25 on sections | B our BM25 (title boost + synonyms) | C BM25 on fixed 60-word windows (20 overlap)
| D TF-IDF cosine on sections (a simple vector search; no neural embeddings, they need a model download) | E hybrid of B and D.
Only questions with a real answer count here (refusing is measured by tests/evaluate.py).
"""
from __future__ import annotations

import argparse
import math
import sys
import tempfile
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import blind_set, eval_set, holdout_set  # noqa: E402
from assistant import guard  # noqa: E402
from assistant.handbook import parse  # noqa: E402
from assistant.qa import MIN_COVERAGE, MIN_SCORE, _is_covered  # noqa: E402
from assistant.retrieval import Index  # noqa: E402
from assistant.text import tokens  # noqa: E402

WINDOW, STEP = 60, 40


class PlainBM25:
    """BM25 over arbitrary documents, no synonyms, no heading boost."""

    def __init__(self, docs: dict[str, str], k1: float = 1.4, b: float = 0.75):
        self.ids = list(docs)
        self.toks = [tokens(t) for t in docs.values()]
        self.avg = sum(map(len, self.toks)) / len(self.toks)
        df = Counter(w for t in self.toks for w in set(t))
        n = len(self.toks)
        self.idf = {w: math.log(1 + (n - f + .5) / (f + .5)) for w, f in df.items()}
        self.k1, self.b = k1, b

    def scores(self, question: str) -> dict[str, float]:
        q, out = tokens(question), {}
        for sid, t in zip(self.ids, self.toks):
            c = Counter(t)
            s = sum(self.idf.get(w, 0) * c[w] * (self.k1 + 1) / (c[w] + self.k1 * (1 - self.b + self.b * len(t) / self.avg)) for w in set(q) if c[w])
            out[sid] = max(out.get(sid, 0), s)
        return out


class TfidfCosine:
    def __init__(self, docs: dict[str, str]):
        self.ids = list(docs)
        toks = [tokens(t) for t in docs.values()]
        df = Counter(w for t in toks for w in set(t))
        self.idf = {w: math.log(len(toks) / f) + 1 for w, f in df.items()}
        self.vecs = [self._vec(t) for t in toks]

    def _vec(self, t: list[str]) -> dict[str, float]:
        c = Counter(t)
        v = {w: (1 + math.log(n)) * self.idf.get(w, 0) for w, n in c.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1
        return {w: x / norm for w, x in v.items()}

    def scores(self, question: str) -> dict[str, float]:
        q = self._vec(tokens(question))
        return {sid: sum(x * v.get(w, 0) for w, x in q.items()) for sid, v in zip(self.ids, self.vecs)}


def rank(scores: dict[str, float]) -> list[str]:
    return [k for k, _ in sorted(scores.items(), key=lambda kv: -kv[1])]


def rrf(*rankings: list[str], k: int = 60) -> list[str]:
    total: Counter = Counter()
    for r in rankings:
        for pos, sid in enumerate(r):
            total[sid] += 1 / (k + pos + 1)
    return [s for s, _ in total.most_common()]


def windows(sections) -> dict[str, str]:
    out = {}
    for s in sections:
        w = (s.title + " " + s.body).split()
        for i in range(0, max(1, len(w) - WINDOW + STEP), STEP):
            out[f"{s.sid}#{i}"] = " ".join(w[i:i + WINDOW])
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--emails", type=int, default=10)
    args = ap.parse_args()
    hits, total = Counter(), 0
    refusals, totals = Counter(), Counter()
    for n in range(args.emails):
        email = f"student{n}@college.edu"
        folder = Path(tempfile.mkdtemp())
        _, path = eval_set.build(email, folder)
        v = eval_set.generate.values(email)
        sections = [s for s in parse(path.read_text(encoding="utf-8")) if not s.superseded]
        docs = {s.sid: s.title + " " + s.title + " " + s.body for s in sections}
        plain, vec, win, ours = PlainBM25(docs), TfidfCosine(docs), PlainBM25(windows(sections)), Index(sections)
        for mod in (eval_set, holdout_set, blind_set):
            for item in mod.questions(v):
                if item.get("kind") == "two-part":
                    continue
                question, _ = guard.strip_injection(item["question"])
                ranked = ours.search(question, k=len(sections))
                top = ranked[0] if ranked else None
                covered = item["section"] is not None
                totals[covered] += 1
                accepted = {
                    "BM25 floor only": top is not None and top.score >= MIN_SCORE,
                    "Coverage 0.55 only": top is not None and top.coverage >= MIN_COVERAGE,
                    "Production rule": _is_covered(top),
                    "Coverage 0.70 only": top is not None and top.coverage >= 0.70,
                }
                for name, decision in accepted.items():
                    refusals[name, covered] += not decision
                if not covered:
                    continue
                a, c, d = rank(plain.scores(question)), [x.split("#")[0] for x in rank(win.scores(question))], rank(vec.scores(question))
                b = [h.section.sid for h in ranked]
                c = list(dict.fromkeys(c))
                total += 1
                for name, r in (("A plain BM25, sections", a), ("B our BM25 + title + synonyms", b), ("C BM25, 60-word windows", c),
                                ("D TF-IDF cosine, sections", d), ("E hybrid B + D (RRF)", rrf(b, d))):
                    hits[name] += r[0] == item["section"]
                    hits[name + " (top-3)"] += item["section"] in r[:3]
    print(f"{total} questions with an answer ({args.emails} handbooks)\n")
    for name in sorted({k.replace(' (top-3)', '') for k in hits}):
        print(f"{name:<34} top-1 {hits[name] / total:6.1%}   top-3 {hits[name + ' (top-3)'] / total:6.1%}")
    print(f"\nRefusal rates on {totals[False]} uncovered and {totals[True]} covered questions")
    for name in accepted:
        print(f"{name:<34} uncovered {refusals[name, False] / totals[False]:6.1%}"
              f"   covered {refusals[name, True] / totals[True]:6.1%}")


if __name__ == "__main__":
    main()
