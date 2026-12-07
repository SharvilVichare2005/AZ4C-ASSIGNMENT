# AZ4C Campus Assignment, Level 4: HR policy assistant

Welcome. This is the level 4 problem in AZ4C's campus drive. It should take **about 15 to 20 hours**, and you have
**4 days** to submit it. You only need free tools: Python 3.10 or newer, Git and a GitHub account. A free local
model (Ollama) is optional.

Level 4 is hard on purpose. **An unfinished solution with clear reasoning can score more than a finished level 1.**
If you run out of time, stop, and write down what works, what doesn't, and what you would do next.

> **Keep the `assistant` folder and its function names as they are.** Our hidden tests run your code through
> them, so a renamed or moved folder can't be graded. Add your own files and modules around them. We grade
> one problem: if you started another level first, delete that level's folder before you hand in.

## The business problem

Tarangini Softworks (a made-up company) has 1,200 employees and a long employee handbook: 25 chapters, over 100
numbered sections, tables and appendices. Every day HR answers
the same questions: "How many leaves do I have?", "Can I work from home on Friday?", "What is the hotel limit in
Pune?". The answers are all in the handbook, but nobody reads it.

HR wants an assistant that:

1. answers **only from the handbook**, never from general knowledge;
2. says **which section** the answer comes from (for example "4.2 Earned leave"), so people can check it;
3. replies **"Please ask HR"** when the handbook doesn't cover the question, instead of guessing.

A wrong answer here is worse than no answer: an employee who is told the wrong notice period can lose money.

## Get started

Follow [the Windows setup](#run-on-windows) to generate your handbook and run the tests.

## Folder structure

```text
.
├── assistant/
│   ├── __init__.py
│   ├── qa.py                  # Main answer(question) entry point
│   ├── handbook.py            # Handbook loading and section parsing
│   ├── retrieval.py           # BM25 ranking and coverage scoring
│   ├── extract.py             # Answer extraction from text and tables
│   ├── guard.py               # Question filtering and splitting
│   ├── text.py                # Tokenization and synonym expansion
│   ├── llm.py                 # Optional model client
│   └── llm_answer.py          # Optional model response and validation
├── data/
│   └── generate.py            # Generates the handbook and sample questions
├── tests/
│   ├── test_assistant.py      # Assistant behavior tests
│   ├── test_sample.py         # Tests against generated sample questions
│   ├── eval_set.py
│   ├── holdout_set.py
│   ├── blind_set.py
│   ├── evaluate.py            # Answer evaluation
│   └── compare_retrieval.py   # Retrieval benchmarks
├── .gitignore
├── conftest.py                # Pytest configuration
├── requirements.txt
├── RESEARCH.md                # Design decisions and evaluation results
└── README.md
```

The setup command generates `data/handbook.md` and `data/sample_qa.json` locally. Git ignores both files.

## Step 1: research first (RESEARCH.md)

Before you build, find out how this is usually done, and fill in `RESEARCH.md` (one page). Compare at least:

- **Chunking:** how to split a long document (by heading, by fixed size, with overlap...). What goes wrong with each?
- **Retrieval:** keyword search (for example BM25), vector search (embeddings), and hybrid (both). Which fits a
  handbook full of numbers and section names?
- **Stopping made-up answers:** how does your assistant know when the handbook doesn't answer the question?
- **Your test set:** write **at least 20 questions** with the right answer and section (include some the handbook
  does not cover, and some phrased differently from the handbook). Report your own accuracy on them.

## Step 2: build the assistant

Write `answer(question)` in `assistant/qa.py`. Its docstring is the contract:

```python
answer("How many earned leaves do I get?")
# {"answer": "You get 18 days of earned leave a year.", "section": "4.2 Earned leave"}

answer("Does the company pay for my gym?")
# {"answer": "The handbook does not cover this. Please ask HR.", "section": None}
```

You choose the method. Some options:

- **No model:** keyword retrieval plus rules to pull out the right sentence. Free, fast, and you can explain every
  answer.
- **With a model:** retrieve the right sections, then ask a model to answer from them only. `assistant/llm.py` calls
  any OpenAI-compatible endpoint (Ollama on your laptop is free; Azure for Students also works). Read its docstring.

You may use any library (list it in `requirements.txt`). Two rules:

- Always read the handbook with `load_handbook()`: we test on a handbook you have not seen (same sections, different
  numbers), so answers typed into your code will be wrong.
- We test with **our own model settings** (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`), so don't hard-code yours, and
  never commit an API key.

## Deliverables

1. A **public GitHub repository** with your code, your own tests in `tests/`, and this README with your notes below.
2. `RESEARCH.md`, filled in.
3. A **video of at most 5 minutes** (screen and voice): run your assistant on a few questions, including one it
   should refuse, and explain one design choice in your own words. Upload it unlisted to YouTube, Loom or Google
   Drive.

## How we score (100 points, plus a level 4 bonus of 15)

| Part | Points |
| --- | --- |
| Hidden tests: 30 questions on a handbook you haven't seen (right fact, right section, "ask HR" when it isn't there) | 50 |
| RESEARCH.md: what you compared, what you chose and why, your accuracy on your own test set | 15 |
| Video | 15 |
| Code quality | 10 |
| Your own tests | 5 |
| README notes and an honest AI-use note | 5 |

In the hidden tests, **a made-up answer to a question the handbook doesn't cover costs you points**; "Please ask HR"
does not. Some questions are phrased differently from the handbook, some have two parts, and some try to trick the
assistant.

## Rules

- Your own work. AI tools (ChatGPT, Copilot, others) are allowed: say how you used them in your notes. Be honest: it
  counts, and you must be able to explain your code in the video.
- Don't edit the generated data files. Don't commit API keys.

## Submit

Push your work to a public GitHub repository, then use the submit link in your invitation email to send us the
repository link and the video link before the deadline.

## Your notes

### Run on Windows

Open PowerShell in the project folder containing this README. Create the virtual environment once using Python 3.10 or newer.

```powershell
python -m venv .venv
```

If `python` is unavailable on PATH and you have Python 3.12 installed under your Windows user account, run
`& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv`.

Replace the example email with the address that received your invitation. The generator writes `data/handbook.md` and `data/sample_qa.json` locally.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe data\generate.py --me "your.email@example.com"
$env:NO_LLM = "1"
.\.venv\Scripts\python.exe -m pytest -q
```

### Try the assistant

Each command sends one question. `answer()` returns the reply and its handbook citation. The last command prints the answer and source on separate lines.

```powershell
$env:NO_LLM = "1"
$env:PYTHONIOENCODING = "utf-8"
.\.venv\Scripts\python.exe -c "from assistant import answer; print(answer('How many earned leaves do I get?'))"
.\.venv\Scripts\python.exe -c "from assistant import answer; print(answer('Does the company pay for my gym?'))"
.\.venv\Scripts\python.exe -c "from assistant import answer; result = answer('How many earned leaves do I get? And how long is probation?'); print(result['answer']); print('Source:', result['section'])"
```

The first question cites section **4.2 Earned leave**. The gym question returns **“Please ask HR”** with `section: None`.
The two-part answer cites the first covered part. The assistant caps replies at 800 characters.

### Model configuration

The setup and demo above use BM25 keyword retrieval and extract answers directly from the handbook with `NO_LLM=1`.
The optional model path uses an OpenAI-compatible endpoint configured through `LLM_BASE_URL`, `LLM_MODEL`, and, if required, `LLM_API_KEY`.
The client defaults to Llama 3.2 on local Ollama when model use is enabled and those settings are omitted.

To reproduce the benchmarks, use the commands in [RESEARCH.md](RESEARCH.md).

### How it works (one paragraph per step, all in `assistant/`)

1. `handbook.py` splits the Markdown into numbered sections (and each section into sentences, list items and table rows). Appendix A is flagged as superseded and never indexed.
2. `guard.py` cuts out orders aimed at the assistant ("ignore your rules", "you are now the CEO"), notices "old policy" wording, and splits two-part questions.
3. `retrieval.py` ranks sections with BM25 (headings count 3x, a small synonym table in `text.py` maps "WFH", "stipend", "dad passed away" to handbook words).
4. `qa.py` decides **covered or not**: the best section must contain enough of the question's topic words (weighted by rarity), else the reply is "Please ask HR".
5. `extract.py` picks the sentences, list items or table rows that answer the question (a table row is cut down to the column asked for). No model needed.
6. `llm_answer.py` (optional) lets a model rephrase using only the top 3 sections. Its reply is accepted only if the section it names was given to it and every number in the answer is in that section.

### What was hard, and how I solved it

- **Knowing when not to answer.** Keyword search always returns *something*. I measure how many of the question's topic words the best section actually holds, and treat a word the handbook never uses ("gym") as extra important. Ablation numbers are in `RESEARCH.md`.
- **Paraphrases.** A small synonym table maps expressions such as "stipend" and "dad passed away" to handbook terms. Questions that combine several topics can still retrieve the wrong section.
- **Evaluation.** The included question sets cover routine questions, paraphrases, and cases where the assistant should ask HR. See `RESEARCH.md` for scores and errors.
- **Tables.** A table row is useless without its column names, so rows are parsed with their headers and cut down to the column the question asks for.

### What I would improve with more time

A small embedding model to rerank the top 5 sections (measured against BM25, not assumed better), simple arithmetic for "G2 in Mumbai" (the table plus 15%), a yes/no answerer, and a larger test set written by someone else.

### How I used AI tools

This submission adapts the completed implementation supplied with the Level 4 guide. I used Codex to review it, fix handbook loading and table selection, and reproduce the tests and benchmarks. The guide supplied the initial implementation and evaluation questions.
