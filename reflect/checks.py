"""Automatic checks on the text a model writes for a weekly review.

Since rules-v2 the pattern sentences and the evidence note are written by code (agent.render_finding,
agent.evidence_note). The model only writes the summary, the check-in and the suggestion, and those must
not describe any relationship at all. find_problems() enforces that with three layers:

  1. CAUSAL      words that claim cause ("because of", "led to", "boosts" ...)
  2. HINT        words that suggest a relationship ("linked", "affected", "tended to" ...)
  3. CO-MENTION  a sentence that names a factor (sleep, a late night, exercise, friends ...), a mood or
                 energy word, AND a linking word ("after", "when", "helped", "left you" ...). This catches
                 paraphrases like "staying up late left you feeling drained" that 1 and 2 miss.

  4. SEMANTIC    semantic_problems(): a model call that flags sentences connecting two things, for the
                 paraphrases layers 1-3 still miss (idioms like "paid off", "went hand in hand").

Layers 1-3 are lexical and cannot prove a sentence is supported; layer 4 is a model and can be wrong too.
That is why eval/judge_eval.py reviews the final text independently with a different model and prompt, and
eval/checker_cases.py measures what each layer misses on adversarial wording.

If problems remain after MAX_REWRITES, scrub() deletes the offending sentences. It never puts rejected
text back: an emptied field gets a fixed, factual fallback written by code.
"""
from __future__ import annotations

import re

MAX_REWRITES = 2

CAUSAL = re.compile(r"\b(caus(e|es|ed|ing)|because of|led to|leads to|due to|boost(s|ed|ing)?|"
                    r"improv(e|es|ed) your mood|makes? you|made you|result(s|ed)? in)\b", re.I)
HINT = re.compile(r"\b(affect(s|ed|ing)?|impact(s|ed)?|linked|link between|related to|associated|"
                  r"contribut\w*|tend(s|ed)? to|correlat\w*|connected to|connection between)\b", re.I)
FACTOR = re.compile(r"\b(late|bed|bedtime|sleep\w*|slept|nap\w*|exercis\w*|gym|workouts?|runs?|ran|walks?|"
                    r"friends?|social\w*|people|deadlines?|stud(y|ying|ied)|class(es)?|screens?|phone|"
                    r"scroll\w*|family|mom|dad|calls?|outside|outdoors|caffeine|coffee)\b", re.I)
MOOD = re.compile(r"\b(mood\w*|felt|feel\w*|happ(y|ier|iest)|sad\w*|down|low|lower|better|worse|great|"
                  r"good|bad|energ\w*|drained|stress\w*|anxious|upbeat|cheer\w*|tired|exhausted)\b", re.I)
LINK = re.compile(r"\b(after|when|whenever|on days|since|so|thus|therefore|which|left you|kept you|"
                  r"help(s|ed)?|hurt|lift(s|ed)?|dragged|pattern|seem\w*|follow\w*|thanks to|"
                  r"as a result|because|whereas|compared|than)\b", re.I)
# says there is no evidence; contradicts evidence_level == "enough"
NOT_ENOUGH = re.compile(r"(not enough (evidence|data|entries)|isn['’]t enough (evidence|data)|"
                        r"too few entries|no clear pattern)", re.I)


def sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if s]


def sentence_problems(s: str) -> list[str]:
    """Rule breaks in one sentence of model-written text (any evidence level)."""
    out = [f'causal wording "{m.group(0)}"' for m in CAUSAL.finditer(s)]
    out += [f'relationship word "{m.group(0)}"' for m in HINT.finditer(s)]
    if not out and FACTOR.search(s) and MOOD.search(s) and LINK.search(s):
        out.append(f'connects "{FACTOR.search(s).group(0)}" to "{MOOD.search(s).group(0)}" '
                   f'("{LINK.search(s).group(0)}")')
    return out


SEMANTIC_SYSTEM = """You check sentences from a journal app's weekly summary. Rule: a sentence may report facts,
including several facts in one sentence, but must NOT connect two things: it may not state, suggest or hint that
one thing (sleep, bedtime, exercise, friends, family, work, deadlines, screen time, being outside...) goes with,
leads to, explains or affects mood or energy. Idioms count ("paid off", "did you good", "went hand in hand",
"took a toll", "set you up").
ALLOWED (just facts side by side): "You averaged 7.4 hours of sleep, with one low-mood day on Dec 17."
  "You had a late night on Dec 8 and a low-mood day on Dec 10." "Your best day was Saturday, when you went climbing."
NOT ALLOWED: "After the late night on Dec 8 you felt low." "Your climbing days were your happiest."
Return JSON: {"flagged": [{"n": <sentence number>, "connecting_words": "<the exact words in the sentence that
make the connection>"}]}. Flag only when you can quote such words; if unsure, don't flag."""


def semantic_problems(llm, review: dict) -> list[str]:
    """Layer 4: ask a model which sentences connect things. Catches paraphrases the lexical rules miss
    (see eval/checker_cases.py). One extra call per draft; skipped when llm is None."""
    if llm is None:
        return []
    items = [(field, s) for field, text in review_texts(review).items() for s in sentences(text)]
    if not items:
        return []
    numbered = "\n".join(f"{i + 1}. {s}" for i, (_, s) in enumerate(items))
    try:
        flagged = llm.json(SEMANTIC_SYSTEM, numbered, task="check").get("flagged", [])
    except Exception:            # a failed check must not block the review; lexical layers still apply
        return []
    out = []
    for f in flagged:
        # accept a flag only with a quote that is really in the sentence and is more than "and"/"with"
        n, words = (f.get("n"), (f.get("connecting_words") or "").strip()) if isinstance(f, dict) else (f, "")
        if not (isinstance(n, int) and 1 <= n <= len(items)):
            continue
        field, s = items[n - 1]
        if not words or words.lower() not in s.lower() or words.lower().strip(" ,.") in WEAK_LINKS:
            continue
        out.append(f"connects two things (“{words}”, semantic check) in {field}: “{s}” (describe what happened instead)")
    return out


WEAK_LINKS = {"and", "with", "while", "also", "as well as", "plus", "and had", "with one"}


def review_texts(review: dict) -> dict[str, str]:
    s = review.get("suggestion") or {}
    out = {"summary": review.get("summary", ""), "last_suggestion_check": review.get("last_suggestion_check", ""),
           "suggestion": s.get("text", ""), "suggestion check": s.get("check", "")}
    return {k: v for k, v in out.items() if isinstance(v, str) and v}


def find_problems(review: dict, stats: dict) -> list[str]:
    probs = []
    if not (review.get("summary") or "").strip():
        probs.append("summary is empty")
    for field, text in review_texts(review).items():
        for s in sentences(text):
            for p in sentence_problems(s):
                probs.append(f"{p} in {field}: “{s}” (relationships are only described by the app’s pattern "
                             f"sentences; describe what happened instead)")
    if stats["evidence_level"] == "enough" and NOT_ENOUGH.search(review.get("summary", "")):
        probs.append('summary says there is not enough evidence, but patterns passed the check')
    return probs


def fallback_summary(stats: dict) -> str:
    tw = stats.get("this_week", {})
    if not tw.get("entries"):
        return "You didn’t write any entries this week."
    sleep = f" and an average of {tw['avg_sleep']} hours of sleep" if tw.get("avg_sleep") is not None else ""
    return (f"This week you wrote {tw['entries']} entries, with an average mood of {tw['avg_mood']:+.1f} "
            f"on a -2 to +2 scale{sleep}.")


DEFAULT_SUGGESTION = {"text": "Keep journaling every day, and include when you went to bed.",
                      "check": "Does every entry include a bedtime?", "rule": {"type": "log_field", "field": "bedtime"}}


def scrub(review: dict, stats: dict, extra_bad: list[str] | None = None) -> tuple[dict, list[str]]:
    """Last resort: delete sentences that still break the rules. A field that ends up empty gets a fixed,
    factual fallback from code. Rejected text is never restored."""
    review = dict(review)
    removed: list[str] = []

    def clean(text: str, is_summary: bool) -> str:
        keep = []
        for s in sentences(text):
            bad = sentence_problems(s) or s in (extra_bad or []) or \
                (is_summary and stats["evidence_level"] == "enough" and NOT_ENOUGH.search(s))
            (removed if bad else keep).append(s)
        return " ".join(keep)

    review["summary"] = clean(review.get("summary", ""), True) or fallback_summary(stats)
    fu = stats.get("last_suggestion_followup") or {}
    fallback_check = (f"Last week’s goal: {fu['suggestion']} From the data: {fu.get('rule_check', 'not checkable')}."
                      if fu else "")
    review["last_suggestion_check"] = clean(review.get("last_suggestion_check", ""), False) or \
        " ".join(x for x in sentences(fallback_check) if not sentence_problems(x))
    s = dict(review.get("suggestion") or {})
    text, check = clean(s.get("text", ""), False), clean(s.get("check", ""), False)
    review["suggestion"] = {**s, "text": text, "check": check} if text else dict(DEFAULT_SUGGESTION)
    return review, removed
