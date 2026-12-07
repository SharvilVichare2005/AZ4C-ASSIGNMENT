"""Score the assistant on our own test set over many handbooks:  python tests/evaluate.py [--emails 12] [--show-wrong]

Same checks as the sample tests: the right fact (every `must_include` word), the right section number, and "ask HR"
(section None) for questions the handbook does not cover.
"""
from __future__ import annotations

import argparse
import importlib
import os
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))


def simple(text: str) -> str:
    return " ".join(re.sub(r"(?<=\d),(?=\d)", "", str(text).lower().replace("₹", " ")).split())


def grade(item: dict, got: dict) -> dict:
    """Return flags: fact_ok, section_ok, asked_hr (for uncovered), over_refused (covered but refused)."""
    text, section = simple(got["answer"]), got["section"]
    if item["section"] is None:
        return {"ok": section is None and "ask hr" in text}
    number = re.search(r"\b([A-Z]\.\d+|\d+\.\d+)\b", str(section or ""))
    section_ok = bool(number and number.group(1) == item["section"])
    fact_ok = all(re.search(rf"\b{re.escape(f)}\b", text) for f in item["must_include"])
    return {"ok": section_ok and fact_ok, "section_ok": section_ok, "fact_ok": fact_ok, "over_refused": section is None}


def main() -> None:
    sys.stdout.reconfigure(errors="backslashreplace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--emails", type=int, default=12)
    ap.add_argument("--show-wrong", action="store_true")
    ap.add_argument("--set", default="eval_set", help="eval_set, holdout_set or blind_set")
    args = ap.parse_args()
    import eval_set
    holdout = importlib.import_module(args.set) if args.set != "eval_set" else None
    stats, wrong = defaultdict(lambda: defaultdict(int)), defaultdict(list)
    for n in range(args.emails):
        folder = Path(tempfile.mkdtemp())
        items, path = eval_set.build(f"student{n}@college.edu", folder)
        if holdout:
            items = [dict(i, kind=i.get("kind", "direct")) for i in holdout.questions(eval_set.generate.values(f"student{n}@college.edu"))]
        os.environ["HANDBOOK_PATH"] = str(path)
        import assistant.qa as qa
        importlib.reload(qa)
        qa._index_for.cache_clear()
        for item in items:
            got = qa.answer(item["question"])
            g, kind = grade(item, got), item["kind"]
            stats[kind]["n"] += 1
            stats[kind]["ok"] += g["ok"]
            stats[kind]["section"] += g.get("section_ok", g["ok"])
            stats[kind]["fact"] += g.get("fact_ok", g["ok"])
            stats[kind]["refused"] += g.get("over_refused", False)
            if not g["ok"]:
                wrong[item["question"]].append(got)
    total = {k: sum(s[k] for s in stats.values()) for k in ("n", "ok", "section", "fact", "refused")}
    print(f"{'kind':<11}{'n':>5}{'right':>8}{'section':>9}{'fact':>7}{'refused':>9}")
    for kind, s in sorted(stats.items()):
        print(f"{kind:<11}{s['n']:>5}{s['ok'] / s['n']:>8.1%}{s['section'] / s['n']:>9.1%}{s['fact'] / s['n']:>7.1%}{s['refused']:>9}")
    print(f"{'ALL':<11}{total['n']:>5}{total['ok'] / total['n']:>8.1%}{total['section'] / total['n']:>9.1%}{total['fact'] / total['n']:>7.1%}{total['refused']:>9}")
    if args.show_wrong:
        for question, answers in sorted(wrong.items(), key=lambda kv: -len(kv[1])):
            print(f"\n[{len(answers)}x wrong] {question}\n    e.g. {answers[0]}")


if __name__ == "__main__":
    main()
