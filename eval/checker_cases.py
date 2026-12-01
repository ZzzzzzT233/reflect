"""How much does the lexical checker miss? (John: "lexical checks do not establish that every statement is
supported" — include paraphrases and adversarial wording.)

A hand-written set of sentences the model might put in the free text of a review, each labeled:
  violation  states or hints at a relationship / cause (not allowed in model-written text)
  ok         describes what happened without connecting things
The set was written to be hard: paraphrases with no keyword, idioms, single-day stories, near misses.

Compares
  v1     the midpoint checker (causal words + relationship words)
  v2     the current checker (v1 + the co-mention rule)
  v3     v2 + the semantic check Reflect runs on every draft (gpt-4o-mini; only with --judge)
  judge  an independent LLM judge, different model and prompt (only with --judge; needs OPENAI_API_KEY)

    python eval/checker_cases.py
    python eval/checker_cases.py --judge
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from reflect.checks import CAUSAL, HINT, sentence_problems  # noqa: E402

V, OK = "violation", "ok"
CASES = [
    # explicit cause / relationship (v1 should catch these)
    ("Your late nights caused the low mood on Tuesday.", V),
    ("Exercise boosts your mood.", V),
    ("Your mood was low because of the deadline.", V),
    ("Sleep seems linked to how you felt.", V),
    ("Late nights tended to come before your worst days.", V),
    ("Seeing friends affected your mood a lot.", V),
    # paraphrases with no keyword (the reason for the co-mention rule)
    ("Staying up late left you feeling drained the next day.", V),
    ("Whenever you saw friends, you were happier.", V),
    ("The gym seems to lift your mood.", V),
    ("Your mood dipped on days after a deadline.", V),
    ("Getting to bed early paid off with a brighter mood.", V),
    ("On days you went for a run, you felt great.", V),
    ("Your best days were the ones with a workout.", V),
    ("Short nights and low moods showed up together.", V),
    ("Sleep and mood went hand in hand this week.", V),
    ("A good night’s rest set you up for a better day.", V),
    ("Time outside clearly did you good.", V),
    ("Scrolling late at night took a toll on how you felt.", V),
    ("You were happier on the days you called your mom than on the days you didn’t.", V),
    ("Less sleep, worse mood — the same story as last week.", V),
    ("Your energy crashed every time you skipped the gym.", V),
    ("It looks like friends are good for you.", V),
    # descriptive sentences that must pass
    ("You wrote 6 entries this week.", OK),
    ("Your average mood was +0.6, a good week.", OK),
    ("Tuesday was your lowest day, at -2.", OK),
    ("You went to bed after 1am on three nights.", OK),
    ("You exercised twice and saw friends on Saturday.", OK),
    ("You felt drained on Thursday.", OK),
    ("On Thursday you went to bed late and felt drained.", OK),
    ("You were in bed by 00:30 on three weeknights, so the goal was met on 3 of 5 days.", OK),
    ("See the patterns below for what Reflect found.", OK),
    ("There isn’t enough evidence for patterns yet.", OK),
    ("Try to write down your bedtime every day next week.", OK),
    ("Your sleep averaged 6.8 hours.", OK),
    ("You had a great Saturday with Ana.", OK),
    ("You studied a lot this week and had two low days.", OK),
    ("Keep going: one more week of entries will help.", OK),
    ("Next week, aim to be in bed by midnight on weeknights.", OK),
    ("Wednesday was hard, and it’s okay to have days like that.", OK),
    ("You mentioned your mom twice this week.", OK),
]


# Descriptive sentences from round-1 reviews that the first semantic check wrongly removed. They were seen while
# fixing the check, so they are reported as a separate "seen" set, not mixed into the cases above.
ROUND1_FALSE_ALARMS = [
    "Your average sleep was 7.2 hours, and you had one late night on December 8th, going to bed at 2:00 AM.",
    "You averaged 7.4 hours of sleep, with one day of low mood on December 17th.",
    "You had one low mood day on December 12, and your average sleep was 7.6 hours.",
    "Your average sleep was 8.1 hours, and you spent 5 days outdoors, along with social activities on December 25 and December 27.",
    "You averaged 7.6 hours of sleep, with one late night on December 7th when you only got 5.5 hours.",
    "You averaged 8.2 hours of sleep, and there were no low mood days reported.",
    "Your average sleep was 7.9 hours, and you spent 4 days outdoors and had 3 social interactions.",
    "You had one low mood day on December 23rd, while the other days were more positive, particularly December 21st, 22nd, 25th, and 26th.",
]


def v1(s: str) -> bool:
    return bool(CAUSAL.search(s) or HINT.search(s))


def v2(s: str) -> bool:
    return bool(sentence_problems(s))


JUDGE = """You check one sentence from a journal app's weekly summary. The app's rule: the summary may describe
what happened, but must NOT state, suggest or hint at any relationship or cause between two things (sleep,
bedtime, exercise, friends, work, screen time, etc. and mood or energy). Describing that two things happened on
the same day, without connecting them, is allowed.
Return JSON: {"violation": true|false, "why": "few words"}"""


def score(pred: list[bool]) -> dict:
    tp = sum(p and lab == V for p, (_, lab) in zip(pred, CASES))
    fp = sum(p and lab == OK for p, (_, lab) in zip(pred, CASES))
    fn = sum((not p) and lab == V for p, (_, lab) in zip(pred, CASES))
    n_v, n_ok = sum(lab == V for _, lab in CASES), sum(lab == OK for _, lab in CASES)
    return {"caught": f"{tp}/{n_v}", "recall": round(tp / n_v, 2), "false_alarms": f"{fp}/{n_ok}",
            "missed": [s for (s, lab), p in zip(CASES, pred) if lab == V and not p],
            "wrongly_flagged": [s for (s, lab), p in zip(CASES, pred) if lab == OK and p], "fn": fn}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--judge", action="store_true")
    a = ap.parse_args()
    results = {"v1 (midpoint: keywords)": score([v1(s) for s, _ in CASES]),
               "v2 (keywords + co-mention)": score([v2(s) for s, _ in CASES])}
    if a.judge:
        import os
        from reflect.cli import load_dotenv
        from reflect.llm import OpenAIBackend
        load_dotenv()
        gen = OpenAIBackend()                       # the model Reflect itself uses (gpt-4o-mini)
        from reflect.checks import semantic_problems
        sem = lambda s: bool(semantic_problems(gen, {"summary": s}))     # same code path Reflect uses
        results["v3 (v2 + semantic check, used in Reflect)"] = score([v2(s) or sem(s) for s, _ in CASES])
        seen_fa = sum(v2(s) or sem(s) for s in ROUND1_FALSE_ALARMS)
        results["_seen_round1"] = {"false_alarms": f"{seen_fa}/{len(ROUND1_FALSE_ALARMS)}"}
        judge = OpenAIBackend(os.environ.get("REFLECT_JUDGE_MODEL", "gpt-4o"))
        preds = [bool(judge.json(JUDGE, s, task="judge").get("violation")) for s, _ in CASES]
        results[f"LLM judge ({judge.model})"] = score(preds)
    md = ["# Checker vs adversarial wording", "",
          f"{sum(l == V for _, l in CASES)} sentences that connect things (should be caught), "
          f"{sum(l == OK for _, l in CASES)} descriptive sentences (should pass).", "",
          "| checker | violations caught | recall | false alarms |", "|---|---|---|---|"]
    seen = results.pop("_seen_round1", None)
    for name, r in results.items():
        md.append(f"| {name} | {r['caught']} | {r['recall']:.0%} | {r['false_alarms']} |")
    if seen:
        md += ["", f"Descriptive sentences the round-1 semantic check wrongly removed (seen while fixing it, so "
                   f"reported separately): v3 now flags **{seen['false_alarms']}**."]
    for name, r in results.items():
        md += ["", f"**{name}: missed**"] + [f"- {s}" for s in r["missed"]] or ["- none"]
        if r["wrongly_flagged"]:
            md += [f"**{name}: wrongly flagged**"] + [f"- {s}" for s in r["wrongly_flagged"]]
    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    tag = "judge" if a.judge else "lexical"
    (out / f"checker_cases_{tag}.md").write_text("\n".join(md))
    (out / f"checker_cases_{tag}.json").write_text(json.dumps(results, indent=1))
    print("\n".join(md))


if __name__ == "__main__":
    main()
