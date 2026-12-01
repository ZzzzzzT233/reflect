# Reflect: an AI journal coach that remembers you

Every day you write a few lines in your journal. Reflect reads each entry and keeps a long-term memory. Once a week it writes a short review. The review:

- checks last week's goal against what you actually wrote,
- shows only the patterns that pass a statistical check, with the dates behind them and wording that matches how strong the evidence is, and
- gives you **one** small goal for next week.

When there isn't enough data, it says so instead of guessing.

This is the term project for MIT 1.125 Agentic Engineering, by Tong Zhou (individual project).

- **Midpoint video:** https://youtu.be/uK2Nv5csEH0
- **Final video:** _[add link]_

## How it works

```
every day   entry ─► EXTRACT (LLM → JSON: mood, sleep, bedtime, activities, people, stressors,
                   │          did you mention last week's goal?)
                   ├► REMEMBER (SQLite: entries, extractions, reviews, goals, your labels)
                   └► ASK one follow-up question if something is missing (LLM)

every week  FIND PATTERNS ─► WRITE PATTERN SENTENCES ─► LLM WRITES SUMMARY ─► CHECK ─► SAVE ─► GOAL
            (Python stats,    (code templates, wording   (no relationships    (4 layers;  (+ evidence   (checked next
             frozen rules)     set by evidence level)     allowed in it)      rewrite x2)  note by code)  week from data)
```

**Design choices, and why**

1. **The model reads and writes; code counts.** Patterns come from a permutation test in plain Python with frozen rules (`RULES_VERSION = "rules-v2"` in `reflect/agent.py`). A pattern needs:
   - at least 10 entries in total,
   - at least 3 days on each side of the comparison,
   - p below 0.05 divided by the number of comparisons run (Bonferroni).
2. **Claims about patterns are written by code, not the model.** Each pattern sentence comes from a template whose wording follows its evidence level:
   - *“fairly clear”* (strong test, ≥ 5 supporting days, ≥ 14 entries): "*Across 21 entries this has held fairly consistently. It shows the two tend to happen together, not which one drives the other.*"
   - *“early sign”* otherwise: "*An early sign, not a firm pattern yet: … With 12 entries, this could still be chance.*"

   A code-written evidence note always says how much data there is ("*Not enough entries for patterns yet: 7 so far, and Reflect needs at least 10*"). So a review cannot invent a pattern or cite a wrong date. (At the midpoint the model wrote these sentences and the checker had to catch mistakes.)
3. **The model's own text is checked, then rewritten.** The summary, check-in and suggestion may describe what happened, but not connect things. Every draft goes through four layers (`reflect/checks.py`):
   - causal words,
   - relationship words,
   - a co-mention rule (a factor + a mood word + a linking word in one sentence),
   - a semantic check by the model for paraphrases.

   A failing draft goes back with the list of problems, at most twice. Anything left is deleted by `scrub()`, which never restores rejected text: an emptied field gets a fixed factual fallback.
4. **Goals are checkable.** Each goal carries a rule (`bedtime_before`, `sleep_at_least`, `activity`, `log_field`), so next week's check-in reports "met on 4 of 5 weeknights" from the data, next to what you said.
5. **Privacy by default.** Everything is stored in local files. Every model call is logged with the exact text sent. Deleting a day removes everything derived from it, and demo mode uses a separate database. See [Privacy](#privacy).

## Install and run

```bash
pip install -r requirements.txt
cp .env.example .env                 # paste your OpenAI key into .env
```

| To | Run |
|---|---|
| Use it as your journal | double-click `start_reflect.command`, or `streamlit run app.py` |
| Demo with a synthetic journal (separate database) | double-click `start_demo.command`, or `streamlit run app.py -- --demo` |
| Import entries written elsewhere | the **Today** tab → *Import entries*, or `python -m reflect.cli import notes.txt` |
| Label your own entries (blind) | the **Label** tab |
| Run every evaluation | `./run_final_eval.sh` (about 15–25 min, well under $1) |
| Offline tests, no key | `python tests/test_core.py` |

`--backend mock` runs the pipeline offline with no key. It is a plumbing test only: extraction returns hand-written labels, and the review is a template. The model is `gpt-4o-mini` (`REFLECT_MODEL` to change it). The independent judge is `gpt-4o` (`REFLECT_JUDGE_MODEL`).

## Evaluation

All results are in `results/`. `results/final/` is written by `./run_final_eval.sh`, and `results/2026-11-1*` are from the midpoint.

| Question | How | Result |
|---|---|---|
| Does a review report real patterns and only those? | `eval/review_eval.py`: 9 midpoint journals (`--set test`) + 9 **fresh** journals made after the rules froze (`--set fresh`): genuine pattern, coincidence, too few entries | _[final run]_ |
| How often do the frozen rules claim a pattern that isn't there? | `eval/false_positive_rate.py`: 500 random journals per kind, gold labels, unseen seeds | no-pattern journals: **2.8%** (95% CI 1.7–4.6%), and only **0.2%** as “fairly clear”. Coincidence: 3.6% / 0.4%. Too few entries: 0%. A genuine pattern is found 75.6% of the time (48% as “fairly clear”) |
| What does the lexical checker miss? | `eval/checker_cases.py`: 22 adversarial sentences that connect things + 18 that don't | midpoint keyword checker caught **6/22**; + co-mention rule **12/22**; 0/18 false alarms. Semantic layer and judge: _[final run]_ |
| Is the final text supported? (independent of the checker) | `eval/judge_eval.py`: a different model and prompt labels every sentence supported / unsupported / overstated | _[final run]_ |
| Where do end-to-end errors come from? | `eval/error_sources.py`: (1) extraction vs labels, (2) patterns from the model's extractions vs from the labels, (3) sentences the judge rejected, model vs code | _[final run]_ |
| Does it work on real entries? | `eval/own_journal_eval.py`: my own journal, labeled blind in the app | _[final run]_ (one person, a few weeks: illustrative only) |
| Goal follow-up | demo journal with a scripted goal (`python -m reflect.cli demo`) | midpoint: 52% → 76% |
| Can deleted data come back? | `tests/test_core.py` | deleting a day removes the entry, its label, every later review and goal, and its API-log lines; the raw database file no longer contains the text (after VACUUM) |

At the midpoint, false patterns were estimated at 4/50 (8%). That small sample's 95% interval is 3–19%. With 500 fresh journals and the rules frozen, the rate is 2.8%, and almost all of those come out as “early sign … could still be chance”, not as a firm pattern.

**Reading test (Abel's suggestion).** `out/reading_sheet_fresh_openai.md` shows each fresh journal's final review as its owner would see it, with three questions:

- Does the wording convey how much evidence there is?
- Does any sentence sound more certain than the data allows?
- Is anything missing?

## Privacy

| What | Where |
|---|---|
| Entries, extracted data, reviews, goals, your labels | `reflect.sqlite` on your computer (demo mode: `out/demo_app.sqlite`) |
| Every call to the model API, with the exact text sent | `api_log.jsonl` next to it (demo mode: `out/demo_api_log.jsonl`) |
| Sent to OpenAI | `extract:<date>` sends that day's entry text, its date and the current goal's text. `question:<date>`, `review:<week>` and `check` send extracted fields, statistics, or the review's own sentences, **never the raw entry text**. |

- None of these files are committed (`.gitignore`). The evaluation of my own journal commits only counts.
- **Delete one day:** use the **Privacy** tab, or `python -m reflect.cli delete --date YYYY-MM-DD`. This removes the entry, its extraction and label, **every review from that week on** (later reviews used it in their statistics), **the goals those reviews set**, and the API-log lines that carried the day. Deleted goals are redacted from other log lines, and the database is VACUUMed. Tested in `tests/test_core.py`.
- **Delete everything:** use the **Privacy** tab (type DELETE), or `python -m reflect.cli wipe --yes`.
- **See what was sent:** use the **Privacy** tab, or `python -m reflect.cli log --show`.
- How OpenAI handles API data is governed by OpenAI's API data policy, not by this app.

## Limitations

- The statistics are simple comparisons over a few weeks of one person's data. Even with the frozen rules, about 3% of random journals produce an “early sign” that isn't real.
- Wording is constrained, not proven. The lexical layers miss paraphrases (12/22 caught), the semantic layer is itself a model, and the judge can be wrong. Rejected sentences are listed in `out/judge_eval_*.md` for a person to read.
- Extraction errors propagate: a misread bedtime can create or hide a pattern. `eval/error_sources.py` measures how often this happened.
- The personal-use part is one person over a few weeks. It shows how the system behaves on real entries, including weeks with too little data. It is not evidence that any pattern holds in general.
- Not medical advice. If an entry suggests a crisis, the app suggests reaching out to someone you trust or a professional.

## Files

```
reflect/agent.py      extraction, follow-up questions, frozen statistics, pattern sentences, weekly review loop
reflect/checks.py     four-layer check of model-written text, scrub fallback
reflect/privacy.py    API log, delete a day / everything
reflect/importer.py   import entries written elsewhere
reflect/db.py         SQLite memory (entries, extractions, reviews, goals, labels)
reflect/llm.py        OpenAI backend + offline mock
reflect/cli.py        demo / add / review / import / delete / wipe / log
app.py                Streamlit app: Today, Trends, Weekly review, Label, Privacy
data/                 demo journal; midpoint test journals; fresh journals (made after freezing the rules)
eval/                 review_eval, false_positive_rate, checker_cases, judge_eval, error_sources,
                      own_journal_eval, goemotions_eval (midpoint, supplementary)
tests/test_core.py    offline tests
```

## External resources

- **OpenAI API** (`gpt-4o-mini` writes, `gpt-4o` judges), **Streamlit**, **pandas**, **SQLite** (Python standard library).
- **GoEmotions** (Demszky et al., ACL 2020): used at the midpoint as supplementary evidence only.
- **Related work:** MindfulDiary (Kim et al., CHI 2024) uses a conversational LLM to support journaling for psychiatric patients. Reflect focuses instead on evidence-calibrated weekly patterns and goal follow-up.
- **AI assistance:** code, tests and documentation were written with help from Claude (Anthropic).
