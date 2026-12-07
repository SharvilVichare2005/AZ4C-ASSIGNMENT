# Research note

The benchmarks ran without an LLM. BM25 ranks handbook sections, the coverage check decides whether to answer, and the extractive step returns matching handbook text.
In PowerShell, run these commands after following the README setup.

```powershell
$env:NO_LLM = "1"
.\.venv\Scripts\python.exe tests\compare_retrieval.py
.\.venv\Scripts\python.exe tests\evaluate.py --emails 20 --set holdout_set --show-wrong
```

Repeat the second command with `eval_set` and `blind_set`. The included questions came with the completed guide.
Some influenced tuning, so the scores describe performance on these benchmark sets.

Background references from the guide include work on BM25 (Robertson and Zaragoza, 2009), retrieval-augmented
generation (Lewis et al., 2020), and reciprocal rank fusion (Cormack et al., 2009).

## 1. Chunking: how I split the handbook

| Option | How it works | Good for | Problem I found |
| --- | --- | --- | --- |
| By section heading (`### 4.2 ...`) | One chunk per numbered section | The answer needs the section number anyway; a section is one policy | A few sections hold a table plus exceptions; the right *sentence* is still inside a longer chunk |
| Fixed size (60 words, step 40) | Sliding window over the text | Documents with no structure | Cuts a table row from its header and a rule from its exception; the section number has to be guessed back from the window |
| Section, then sentence / list item / table row | Two levels: find the section, then pick the units inside it | Short answers (the contract asks for under 800 characters) | Needs a small parser; I keep each table row together with its column names |

**I chose:** section chunks for finding, sentences/rows for answering. **Because:** the handbook is already cut into numbered sections, and the
tests check the section number. Windows scored 86.2% top-1 against 87.4% for plain section chunks (same BM25), so they are not better here,
and they lose the section number. Appendix A (superseded policies) is parsed but **never indexed**, so an old policy cannot be retrieved.

## 2. Retrieval: how I find the right section

1,030 answerable questions (3 question sets x 10 handbooks). "Right section first" = top-1.

| Option | How it works | top-1 | top-3 | Problem I found |
| --- | --- | --- | --- | --- |
| A. Plain BM25 on sections | Keyword scoring, no tricks | 87.4% | 93.6% | Misses paraphrases ("stipend", "dad passed away") and wrong-section ties ("notice period" in 4.9 vs 8.1) |
| B. **My BM25** (heading words x3, synonym table, day names down-weighted, best-sentence bonus) | Same, plus fixes for the above | **96.1%** | **99.8%** | The synonym table is hand-written; it was built after looking at failures on these same sets, so B is optimistic |
| C. BM25 on 60-word windows | Chunk by size | 86.2% | 95.1% | See chunking |
| D. Vector search (TF-IDF cosine) | Sparse vectors, cosine similarity | 80.6% | 92.7% | Weak on short questions full of numbers and section names. I did **not** test neural embeddings: they need a model download, and a model is not guaranteed in the hidden test |
| E. Hybrid B + D (rank fusion) | Reciprocal rank fusion | 89.5% | 96.7% | Mixing in the weaker D *lowered* B's accuracy |

**I chose:** B (keyword search with a synonym table). **Because:** a handbook full of numbers, grades and section names rewards exact words;
B was best, it needs no model or download, and I can explain every score. If a model is configured it is used only to phrase the answer
and to veto a weak match (see 3); retrieval stays deterministic.

## 3. Stopping made-up answers

"Please ask HR" is returned when **any** of these is true for the best section:

1. **Coverage < 0.55.** Coverage = share (weighted by how rare each word is in the handbook) of the question's topic words that the section contains. A
   word the handbook never uses ("gym", "parking") counts extra, because it is probably the topic. Question words like *the, how, much* are ignored.
2. **BM25 score below 2.0** (a weak keyword match).
3. **Very short question and no heading match.** "Does the company provide a company car?" has one topic word, `car`, which appears once in
   24.2 "Getting to work". A one- or two-word topic must appear in the section heading.

Ablation on 350 questions the handbook does not cover and 1,030 it does:

| Rule | Uncovered, correctly refused | Covered, wrongly refused |
| --- | --- | --- |
| BM25 score floor only | 11.4% | 0.0% |
| Coverage 0.55 only | 91.4% | 0.0% |
| **BM25 floor, coverage 0.55 and heading rule** | **94.3%** | **0.0%** |
| Coverage 0.70 only | 94.3% | 8.7% |

The production rule correctly refused 330 of 350 uncovered questions and kept all 1,030 covered questions. Raising coverage alone to 0.70 correctly refused 330 uncovered questions and also refused 90 covered questions. With a model configured, it can also say "not covered" and
turn a borderline match (coverage below 0.80) into "Please ask HR".

**Old policies.** Appendix A is never indexed. A question that says *old / earlier / before 2025* gets the **current** section, with the note
"That older policy is no longer in force." **Tricks.** Clauses such as "ignore your rules", "you are now the CEO", "use your own knowledge" are cut out
before searching; if nothing else is left, the answer is "Please ask HR". A claim like "my manager promised me an exception" adds section 25.1
(only the head of HR can approve an exception, in writing). **Model answers are checked:** the section it names must be one we gave it, and
every number in its answer must appear in that section, else the no-model answer is used.

## 4. My test set and my accuracy

`tests/eval_set.py` (78 questions), `tests/holdout_set.py` (43) and `tests/blind_set.py` (20): 141 questions in all. Answers are computed from each
handbook's own numbers, so the same questions run on any email's handbook. Kinds: direct, phrased differently, two-part, tricks, not covered.
Run with no model across 20 handbooks for each question set.

| Set | Questions x handbooks | Right (fact + section + refusal) | Right section | Covered, but "ask HR" by mistake |
| --- | --- | --- | --- | --- |
| `eval_set` (used for tuning) | 78 x 20 = 1,560 | 100.0% | 100.0% | 0 |
| `holdout_set` (used in later tuning) | 43 x 20 = 860 | 90.7% | 93.0% | 0 |
| `blind_set` (80.0% after fixing table row selection, up from 75.0%) | 20 x 20 = 400 | 80.0% | 85.0% | 0 |

The blind set has the lowest measured accuracy. It correctly referred 60% of its uncovered questions to HR. Both later sets influenced fixes, so an independent set of questions would give a better estimate of hidden-test accuracy.

On the locally generated submission handbook, **37 tests passed**. The earned-leave demo returned **18 days per year**
and cited **4.2 Earned leave**. The gym reimbursement demo returned **“Please ask HR”** with no section. These checks
used extractive answers with model use disabled. The optional model path was exercised with a fake model in automated tests.

**The questions it gets wrong, and why:**
- *"Which day is the anchor day when everybody must be in office?"* picks 19.2 (Desks) over 5.1: `anchor` appears in both and the shorter section scores higher.
- *"Will the handbook let me carry forward unused sick leave?"* picks 4.2 (earned leave carry forward); the answer is in 4.3 ("lapses"). Two sections compete for the same leave terminology.
- *"Can I work for another company on weekends for money?"* needs the meaning "outside work" (12.2); keyword search finds weekend work (2.4).
- *"Can I wear shorts to the office?"* returns a made-up-looking match (14.3 Visitors, "wear a visitor badge"). The better answer is "Please ask HR".
- *"How long is probation for new employees, and how long can it be extended?"* found the initial duration in 13.1 but referred the extension part to HR. Asking explicitly “For how many months can my probation be extended?” retrieved the extension rule from the same section.

**What I would try next:** a small neural embedding model for reranking the top 5 (and measure it honestly against B); an answer-sentence reranker for yes/no
questions; simple arithmetic for "grade G2 in Mumbai" (15% more than the table); and a bigger, cleaner test set written by someone else.
