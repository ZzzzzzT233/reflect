"""The Reflect agent: extract -> remember -> find patterns -> review -> follow up.

Design choice: the LLM does the language work (reading entries, writing the
review), while counting and pattern statistics are computed in plain Python so
the review can only cite patterns that are actually in the data.
"""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from statistics import mean

from .checks import MAX_REWRITES, find_problems, scrub, semantic_problems
from .db import Memory

ACTIVITIES = ["exercise", "studying", "deadline_work", "class", "social", "family_call",
              "outdoors", "rest", "screen_time", "chores"]
EMOTIONS = ["admiration", "amusement", "anger", "annoyance", "approval", "caring", "confusion",
            "curiosity", "desire", "disappointment", "disapproval", "disgust", "embarrassment",
            "excitement", "fear", "gratitude", "grief", "joy", "love", "nervousness", "optimism",
            "pride", "realization", "relief", "remorse", "sadness", "surprise", "neutral"]

EXTRACT_SYSTEM = f"""You read one private journal entry and return structured data as JSON.
Return exactly these keys:
- mood_score: integer from -2 (very bad) to 2 (very good), overall mood of the day
- emotions: 1-3 labels, only from {EMOTIONS}
- sleep_hours: number of hours slept LAST NIGHT if stated or clearly implied, else null
- bedtime: time they went to bed LAST NIGHT as "HH:MM" 24h (e.g. "01:30"), else null
- activities: only from {ACTIVITIES}
- people: short names/roles of people they spent time with or talked to (e.g. "Mia", "mom"), [] if none
- stressors: 0-3 short phrases naming EXTERNAL causes of stress (e.g. "problem set", "midterm",
  "group project", "argument with roommate"). Never feelings or mood words ("tired", "felt awful",
  "everything felt heavy" are NOT stressors; they belong in mood_score/emotions). [] if none
- highlights: 0-2 short phrases
- suggestion_followup: {{"mentioned": bool, "followed": true/false/null, "evidence": short quote or ""}}
  about the ACTIVE SUGGESTION given below (mentioned=false if the entry says nothing about it)
- risk_flag: true only if the entry suggests self-harm or a crisis
Do not invent facts that are not in the entry."""

QUESTION_SYSTEM = """You are Reflect, a warm, brief journaling companion. Given today's extracted data,
what is missing, and the user's active goal, ask ONE short follow-up question (max 20 words)
that would most help the weekly review. Prefer asking about the active goal if today's entry didn't
mention it. Return JSON: {"question": "..."}"""

REVIEW_SYSTEM = """You are Reflect, a warm but concrete journal coach writing the text parts of a weekly review.
The app itself writes the pattern sentences and the evidence note (DATA.patterns, DATA.evidence_note) and shows
them under your text. Your job is only the summary, the check-in on last week's goal, and one suggestion.
Rules for everything you write:
- Describe what happened this week using ONLY facts already in DATA.this_week: entries, avg_mood_1dp (quote it
  as written), mood_word (use exactly this phrase for the average; never another label like "good" or "low"),
  avg_sleep, low_mood_dates, late_night_dates, best_days, missing_days_this_week. Do not count, average or date
  anything yourself, and never name a date that is not in one of those lists.
- Do NOT describe any relationship between things (sleep, bedtime, activities, people, stress) and mood or
  energy, not even as a hint ("after a late night you felt low", "exercise days were better", "seems linked").
  Relationships are covered only by the app's pattern sentences. You may say "see the patterns below".
- Never claim cause: no "because of", "led to", "due to", "boosts", "makes you", "improves your mood".
- Mood is on a -2..+2 scale (-2 very bad … +2 very good); describe the week's average only with mood_word.
- If DATA.evidence_level is "not_enough", say plainly that there isn't enough evidence for patterns yet.
- Check-in: use DATA.last_suggestion_followup only (rule_check is computed from the data; self_report is what the
  entries said). If there was no goal, return "". Be honest and kind; don't claim effort the data doesn't show.
- Suggestion: exactly ONE small, specific thing for next week that the journal can show. If evidence is not
  enough, it can simply be to keep journaling and include bedtime every day; then use the rule
  {"type": "log_field", "field": "bedtime"}. Phrase "check" as a question, e.g. "Does every entry include a bedtime?"
- Plain, friendly English. No therapy jargon. Not medical advice. If any day has risk_flag=true, gently
  encourage reaching out to someone they trust or a professional.
Return JSON: {"summary": "2-3 sentences", "last_suggestion_check": "1-2 sentences, or empty if there was no goal",
"suggestion": {"text": "...", "check": "how the journal will show it", "rule": <one rule below>}}
The suggestion's "rule" must let the app check it from the journal data. Use exactly one of:
  {"type": "bedtime_before", "time": "HH:MM", "weeknights_only": true|false}
  {"type": "sleep_at_least", "hours": <number>}
  {"type": "activity", "activity": <one of %s>, "min_days": <int>}
  {"type": "log_field", "field": "bedtime" | "sleep_hours"}
  {"type": "none"}   (only if nothing above fits)""" % ACTIVITIES


# ---------------------------------------------------------------- helpers
def week_start(d: str) -> str:
    x = date.fromisoformat(d)
    return (x - timedelta(days=x.weekday())).isoformat()


def week_days(ws: str) -> list[str]:
    s = date.fromisoformat(ws)
    return [(s + timedelta(days=i)).isoformat() for i in range(7)]


def bedtime_minutes(hhmm: str | None) -> int | None:
    """Minutes after 18:00, so 23:00 -> 300 and 01:30 -> 450."""
    if not hhmm:
        return None
    try:
        h, m = map(int, hhmm.split(":"))
    except ValueError:
        return None
    t = h * 60 + m
    if t < 12 * 60:
        t += 24 * 60
    return t - 18 * 60


LATE = bedtime_minutes("01:00")


def is_late_night(x: dict) -> bool:
    b = bedtime_minutes(x.get("bedtime"))
    s = x.get("sleep_hours")
    return (b is not None and b >= LATE) or (s is not None and s < 6)


# ---------------------------------------------------------------- agent
class Reflect:
    def __init__(self, memory: Memory, llm, scripted_goal: dict | None = None):
        self.mem = memory
        self.llm = llm
        self.scripted_goal = scripted_goal  # {"text", "check", "rule"}; only used by evaluations

    # 1. daily: extract + remember + follow-up question
    def add_entry(self, d: str, text: str) -> tuple[dict, str | None]:
        self.mem.add_entry(d, text)
        sugg = self.mem.active_suggestion()
        user = (f"ACTIVE SUGGESTION: {sugg['text'] if sugg else 'none'}\n"
                f"DATE: {d}\nENTRY:\n{text}")
        data = self.llm.json(EXTRACT_SYSTEM, user, task=f"extract:{d}")
        data = self._clean(data)
        self.mem.save_extraction(d, data)
        return data, self._follow_up(d, data, sugg)

    def _clean(self, x: dict) -> dict:
        x["mood_score"] = max(-2, min(2, int(x.get("mood_score", 0) or 0)))
        x["emotions"] = [e for e in x.get("emotions", []) if e in EMOTIONS][:3] or ["neutral"]
        x["activities"] = [a for a in x.get("activities", []) if a in ACTIVITIES]
        x.setdefault("people", [])
        x["stressors"] = [s.strip().lower() for s in x.get("stressors", []) if isinstance(s, str) and s.strip()][:3]
        x.setdefault("highlights", [])
        x.setdefault("suggestion_followup", {"mentioned": False, "followed": None, "evidence": ""})
        x["risk_flag"] = bool(x.get("risk_flag", False))
        return x

    def _follow_up(self, d: str, data: dict, sugg: dict | None) -> str | None:
        missing = [k for k in ("sleep_hours", "bedtime") if data.get(k) is None]
        # only nudge about the goal if it hasn't come up today or in the previous entry
        prev = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
        prev_x = self.mem.extractions(prev, prev).get(prev, {})
        goal_unmentioned = bool(sugg) and not data["suggestion_followup"].get("mentioned") \
            and not prev_x.get("suggestion_followup", {}).get("mentioned")
        if not missing and not goal_unmentioned:
            return None
        user = json.dumps({"today": data, "missing": missing,
                           "active_goal": sugg["text"] if sugg else None})
        return self.llm.json(QUESTION_SYSTEM, user, task=f"question:{d}").get("question")

    # 2. weekly: compute stats in Python, let the LLM write the review
    def weekly_review(self, ws: str) -> tuple[dict, dict]:
        days = week_days(ws)
        week = self.mem.extractions(days[0], days[-1])
        history = self.mem.extractions(None, None)
        history = {d: x for d, x in history.items() if d <= days[-1]}
        sugg = self.mem.active_suggestion()
        quality = data_quality(history, days)
        patterns = find_patterns(history) if quality["enough_for_patterns"] else []
        stats = {
            "week_start": ws,
            "this_week": self._week_stats(week),
            "data_quality": quality,
            "previous_weeks": [{"week_start": w, **s["this_week"]} for w, s, _ in self.mem.reviews() if w < ws],
            "computed_patterns": patterns,
            "observations": recurring_stressors(history),
            "last_suggestion_followup": followup_summary(sugg, week),
            "days": {d: {k: x[k] for k in ("mood_score", "emotions", "sleep_hours", "bedtime",
                                           "activities", "people", "stressors", "risk_flag")}
                     for d, x in week.items()},
        }
        stats["evidence_level"] = "enough" if patterns else "not_enough"
        stats["evidence_note"] = evidence_note(quality, patterns)
        stats["patterns"] = [{"key": p["key"], "level": p["level"], "finding": p["finding"]} for p in patterns]
        review = self.llm.json(REVIEW_SYSTEM, "DATA:\n" + json.dumps(stats), task=f"review:{ws}")
        review = self._check_and_rewrite(review, stats)
        # facts the reader relies on are attached by code, never taken from the model
        review["evidence_level"] = stats["evidence_level"]
        review["evidence_note"] = stats["evidence_note"]
        review["patterns"] = [{"key": p["key"], "level": p["level"], "finding": p["finding"],
                               "evidence_dates": p["dates"]} for p in patterns]
        self.mem.save_review(ws, stats, review)
        s = review.get("suggestion") or {}
        if self.scripted_goal:              # evaluation mode: keep a fixed goal so follow-up can be scored
            g = self.scripted_goal
            self.mem.set_suggestion(ws, g["text"], g["check"], validate_rule(g["rule"]))
        elif s.get("text"):
            self.mem.set_suggestion(ws, s["text"], s.get("check", ""), validate_rule(s.get("rule")))
        return stats, review

    def _check_and_rewrite(self, review: dict, stats: dict) -> dict:
        """Check the draft against the rules in checks.py. If it breaks any, send it back with the list of
        problems (up to MAX_REWRITES times). Anything still wrong is fixed by checks.scrub()."""
        problems = first = find_problems(review, stats) + semantic_problems(self.llm, review)
        rewrites = 0
        while problems and rewrites < MAX_REWRITES:
            rewrites += 1
            user = ("DATA:\n" + json.dumps(stats) + "\n\nYOUR PREVIOUS DRAFT:\n" + json.dumps(review) +
                    "\n\nThe draft broke these rules:\n- " + "\n- ".join(problems) +
                    "\nRewrite the whole JSON so every problem is fixed. Keep everything that was fine.")
            review = self.llm.json(REVIEW_SYSTEM, user, task=f"review:{stats['week_start']}")
            problems = find_problems(review, stats) + semantic_problems(self.llm, review)
        removed = []
        if problems:
            flagged = [p.rsplit(": “", 1)[1].rsplit("”", 1)[0] for p in problems if "semantic check" in p and ": “" in p]
            review, removed = scrub(review, stats, extra_bad=flagged)
            problems = find_problems(review, stats)
        review["checks"] = {"first_draft_problems": first, "rewrites": rewrites,
                            "removed_sentences": removed, "final_problems": problems}
        return review

    @staticmethod
    def _week_stats(week: dict) -> dict:
        if not week:
            return {"entries": 0}
        moods = [x["mood_score"] for x in week.values()]
        sleeps = [x["sleep_hours"] for x in week.values() if x.get("sleep_hours") is not None]
        acts: dict[str, int] = {}
        for x in week.values():
            for a in x["activities"]:
                acts[a] = acts.get(a, 0) + 1
        return {
            "entries": len(week),
            "avg_mood": round(mean(moods), 2),
            "avg_sleep": round(mean(sleeps), 1) if sleeps else None,
            "low_mood_days": sum(m <= -1 for m in moods),
            "low_mood_dates": [d for d, x in week.items() if x["mood_score"] <= -1],
            "late_nights": sum(is_late_night(x) for x in week.values()),
            "late_night_dates": [d for d, x in week.items() if is_late_night(x)],
            "best_days": [d for d, x in week.items() if x["mood_score"] >= 2],
            "mood_word": mood_word(mean(moods)),
            "avg_mood_1dp": f"{mean(moods):+.1f}",
            "activity_counts": dict(sorted(acts.items(), key=lambda kv: -kv[1])),
        }


def mood_word(avg: float) -> str:
    """The one phrase the review may use for the week's average mood (-2..+2), so wording is consistent."""
    if avg <= -1.0:
        return "a low week"
    if avg <= -0.25:
        return "a somewhat low week"
    if avg < 0.25:
        return "a neutral week"
    if avg < 0.75:
        return "a mildly positive week"
    if avg < 1.5:
        return "a good week"
    return "a very good week"


# ---------------------------------------------------------------- evidence rules
MIN_ENTRIES = 10        # need at least this many entries in total before claiming any pattern
MIN_GROUP = 3           # each side of a comparison needs at least this many days
P_MAX = 0.05            # permutation-test threshold: how often chance alone gives a gap this big
N_PERM = 2000
RULES_VERSION = "rules-v2, frozen 2026-11-30"   # change only with a new version name; evals report it

ACT_LABEL = {"exercise": "exercise", "studying": "studying", "deadline_work": "deadline work",
             "class": "class", "social": "friends", "family_call": "a family call",
             "outdoors": "time outdoors", "rest": "rest", "screen_time": "screen time", "chores": "chores"}


def render_finding(c: dict) -> str:
    """Pattern sentences are written by code, not the model, and their wording follows the evidence
    level: 'clear' = strong test result, at least 5 supporting days and 14+ entries; otherwise 'early'."""
    n, N, clear = c["numbers"], c["n_entries"], c["level"] == "clear"
    if c["key"] == "sleep_mood":
        core = (f"{n['late_low']} of your {n['low_days']} low-mood days came after a late night "
                f"(bed after 1am or under 6 hours of sleep), compared with {n['other_rate']:.0%} of your other days.")
        extra = (f" The day before those late nights was usually a day with {ACT_LABEL.get(n['before'], n['before'])} "
                 f"({n['before_count']} times).") if n.get("before") else ""
    else:
        what = "days you saw or talked to someone" if c["key"] == "people" else \
            f"days with {ACT_LABEL.get(c['key'].split(':', 1)[1], c['key'])}"
        core = (f"Your mood averaged {n['with']:+.1f} on {what} and {n['without']:+.1f} on other days "
                f"({n['n_with']} vs {n['n_without']} days, on a -2 to +2 scale).")
        extra = ""
    if clear:
        return (f"{core}{extra} Across {N} entries this has held fairly consistently. "
                f"It shows the two tend to happen together, not which one drives the other.")
    return f"An early sign, not a firm pattern yet: {core[0].lower() + core[1:]}{extra} With {N} entries, this could still be chance."


def evidence_note(quality: dict, patterns: list[dict]) -> str:
    """One plain sentence, written by code, telling the reader how much evidence there is."""
    N = quality["total_entries"]
    if not quality["enough_for_patterns"]:
        return (f"Not enough entries for patterns yet: {N} so far, and Reflect needs at least {MIN_ENTRIES} "
                f"before it looks for any.")
    if not patterns:
        return f"No pattern passed Reflect’s check across your {N} entries, so this review doesn’t claim any."
    clear = sum(p["level"] == "clear" for p in patterns)
    early = len(patterns) - clear
    parts = ([f"{clear} fairly clear pattern{'s' if clear > 1 else ''}"] if clear else []) + \
            ([f"{early} early sign{'s' if early > 1 else ''}"] if early else [])
    return f"Across your {N} entries, Reflect found {' and '.join(parts)}."


def data_quality(history: dict[str, dict], week: list[str]) -> dict:
    dates = sorted(history)
    span = (date.fromisoformat(dates[-1]) - date.fromisoformat(dates[0])).days + 1 if dates else 0
    return {
        "total_entries": len(dates),
        "days_covered": span,
        "coverage": round(len(dates) / span, 2) if span else 0.0,
        "entries_this_week": sum(d in history for d in week),
        "missing_days_this_week": [d for d in week if d not in history],
        "enough_for_patterns": len(dates) >= MIN_ENTRIES,
        "rules_version": RULES_VERSION,
        "rule": f"patterns need >= {MIN_ENTRIES} entries in total, >= {MIN_GROUP} days on each side of a "
                f"comparison, and a permutation test p < {P_MAX} divided by the number of comparisons",
    }


def _perm_p(values: list[float], in_group: list[bool], observed: float, stat) -> float:
    """Share of random relabelings (same group sizes) whose statistic is >= the observed one."""
    rng = random.Random(0)          # deterministic, so tests are repeatable
    labels = list(in_group)
    hits = 0
    for _ in range(N_PERM):
        rng.shuffle(labels)
        if stat(values, labels) >= observed - 1e-12:
            hits += 1
    return (hits + 1) / (N_PERM + 1)


def _mean_gap(values, labels):
    a = [v for v, l in zip(values, labels) if l]
    b = [v for v, l in zip(values, labels) if not l]
    return abs(mean(a) - mean(b))


# ---------------------------------------------------------------- pattern finding
def find_patterns(h: dict[str, dict], min_n: int = MIN_GROUP) -> list[dict]:
    """Explainable statistics over all history. A candidate is kept only if it has enough days on
    both sides AND a permutation test says chance alone rarely produces a gap that big."""
    out = []          # candidates with a p-value
    n_tests = 0       # every comparison we were allowed to run counts (multiple-testing correction)
    dates = sorted(h)
    if len(dates) < MIN_ENTRIES:
        return out
    moods = [h[d]["mood_score"] for d in dates]

    # (a) low mood linked to a late night (bed after 01:00 or < 6h sleep)
    late = [is_late_night(h[d]) for d in dates]
    low = [m <= -1 for m in moods]
    n_low, n_late = sum(low), sum(late)
    if n_low >= 2 and n_late >= 2 and len(dates) - n_low >= min_n:
        n_tests += 1
        def late_gap(_, labels):  # labels = "is low" relabeled; compare late-night rates
            lo = [l for l, x in zip(late, labels) if x]
            ot = [l for l, x in zip(late, labels) if not x]
            return sum(lo) / len(lo) - sum(ot) / len(ot)
        obs = late_gap(None, low)
        if obs >= 0.3:
            p = _perm_p(moods, low, obs, late_gap)
            if True:
                ln_low = [d for d, l, x in zip(dates, late, low) if l and x]
                causes: dict[str, int] = {}
                for d in ln_low:
                    prev = (date.fromisoformat(d) - timedelta(days=1)).isoformat()
                    for a in h.get(prev, {}).get("activities", []):
                        causes[a] = causes.get(a, 0) + 1
                base = {a: sum(a in h[d]["activities"] for d in dates) / len(dates) for a in causes}
                causes = {a: c for a, c in causes.items() if c >= 2}
                top = max(causes, key=lambda a: causes[a] * (causes[a] / len(ln_low)) / max(base[a], 1e-9)) \
                    if causes else None
                out.append({
                    "key": "sleep_mood", "dates": ln_low, "p_value": round(p, 4), "strength": round(obs, 2),
                    "numbers": {"late_low": len(ln_low), "low_days": n_low,
                                "other_rate": round(sum(l for l, x in zip(late, low) if not x) / (len(dates) - n_low), 2),
                                "before": top, "before_count": causes.get(top) if top else None},
                })

    # (b) activities linked to better / worse mood
    for a in ACTIVITIES:
        grp = [a in h[d]["activities"] for d in dates]
        if min_n <= sum(grp) <= len(dates) - min_n:
            n_tests += 1
            obs = _mean_gap(moods, grp)
            if obs >= 0.7:
                p = _perm_p(moods, grp, obs, _mean_gap)
                if True:
                    w = [m for m, g in zip(moods, grp) if g]
                    wo = [m for m, g in zip(moods, grp) if not g]
                    out.append({"key": f"activity:{a}", "dates": [d for d, g in zip(dates, grp) if g],
                                "p_value": round(p, 4), "strength": round(obs / 2, 2),
                                "numbers": {"with": round(mean(w), 1), "without": round(mean(wo), 1),
                                            "n_with": len(w), "n_without": len(wo)}})

    # (c) time with people
    grp = [bool(h[d]["people"]) for d in dates]
    if min_n <= sum(grp) <= len(dates) - min_n:
        n_tests += 1
        obs = _mean_gap(moods, grp)
        if obs >= 0.7:
            p = _perm_p(moods, grp, obs, _mean_gap)
            if True:
                w = [m for m, g in zip(moods, grp) if g]
                wo = [m for m, g in zip(moods, grp) if not g]
                out.append({"key": "people", "dates": [d for d, g in zip(dates, grp) if g],
                            "p_value": round(p, 4), "strength": round(obs / 2, 2),
                            "numbers": {"with": round(mean(w), 1), "without": round(mean(wo), 1),
                                        "n_with": len(w), "n_without": len(wo)}})

    # keep only candidates that survive a Bonferroni correction over all comparisons we ran
    alpha = P_MAX / max(1, n_tests)
    out = [c for c in out if c["p_value"] < alpha]
    for c in out:
        c["tests_run"] = n_tests
        c["alpha"] = round(alpha, 4)
        c["n_entries"] = len(dates)
        support = c["numbers"]["late_low"] if c["key"] == "sleep_mood" else c["numbers"]["n_with"]
        c["level"] = "clear" if (c["p_value"] < alpha / 5 and support >= 5 and len(dates) >= 14) else "early"
        c["finding"] = render_finding(c)

    return sorted(out, key=lambda p: -p["strength"])


def recurring_stressors(h: dict[str, dict], min_n: int = MIN_GROUP) -> list[dict]:
    """Descriptive counts ("'midterm' came up 4 times"). These are observations, not patterns:
    they say nothing about a relationship, so they never make the evidence level 'enough'."""
    st: dict[str, list[str]] = {}
    for d in sorted(h):
        for s in h[d]["stressors"]:
            st.setdefault(s.lower(), []).append(d)
    return [{"key": f"stressor:{s}", "finding": f"'{s}' came up {len(ds)} times", "dates": ds}
            for s, ds in sorted(st.items(), key=lambda kv: -len(kv[1])) if len(ds) >= min_n]


def validate_rule(rule) -> dict:
    """Keep only rules the app can check from extracted data; anything else becomes {"type": "none"}."""
    if not isinstance(rule, dict):
        return {"type": "none"}
    t = rule.get("type")
    try:
        if t == "bedtime_before" and bedtime_minutes(rule.get("time")) is not None:
            return {"type": t, "time": rule["time"], "weeknights_only": bool(rule.get("weeknights_only", False))}
        if t == "sleep_at_least" and 3 <= float(rule.get("hours")) <= 12:
            return {"type": t, "hours": float(rule["hours"])}
        if t == "activity" and rule.get("activity") in ACTIVITIES:
            return {"type": t, "activity": rule["activity"], "min_days": max(1, min(7, int(rule.get("min_days", 1))))}
        if t == "log_field" and rule.get("field") in ("bedtime", "sleep_hours"):
            return {"type": t, "field": rule["field"]}
    except (TypeError, ValueError):
        pass
    return {"type": "none"}


def check_rule_day(rule: dict, d: str, x: dict) -> bool | None:
    """Did this day's entry meet the rule? None = rule doesn't apply or the data is missing."""
    t = rule.get("type")
    if t == "bedtime_before":
        # an entry reports LAST night's bedtime, so Mon-Fri entries are the Sun-Thu "weeknights"
        if rule.get("weeknights_only") and date.fromisoformat(d).weekday() > 4:
            return None
        b = bedtime_minutes(x.get("bedtime"))
        return None if b is None else b < bedtime_minutes(rule["time"])
    if t == "sleep_at_least":
        s = x.get("sleep_hours")
        return None if s is None else s >= rule["hours"]
    if t == "activity":
        return rule["activity"] in x.get("activities", [])
    if t == "log_field":
        return x.get(rule["field"]) is not None
    return None


def followup_summary(sugg: dict | None, week: dict) -> dict | None:
    """How last week's suggestion went. The rule check is computed from data; the self-report is what
    the extractor read in the entries ("I stopped at 12:30 like I planned")."""
    if not sugg:
        return None
    f = [x["suggestion_followup"] for x in week.values()]
    yes = sum(1 for x in f if x.get("mentioned") and x.get("followed") is True)
    no = sum(1 for x in f if x.get("mentioned") and x.get("followed") is False)
    rule = sugg.get("rule") or {"type": "none"}
    res = {"suggestion": sugg["text"], "check": sugg["check"], "rule": rule,
           "self_report": f"said they followed it on {yes} day(s), missed on {no}, "
                          f"didn't mention it on {len(f) - yes - no}"}
    if rule["type"] != "none":
        vals = [check_rule_day(rule, d, x) for d, x in sorted(week.items())]
        met, n = sum(v is True for v in vals), sum(v is not None for v in vals)
        if rule["type"] == "activity":
            ok = met >= rule["min_days"]
            res["rule_check"] = (f"'{rule['activity']}' on {met} day(s) this week (goal {rule['min_days']}): "
                                 f"{'met' if ok else 'not met'}")
        else:
            res["rule_check"] = f"met on {met} of {n} applicable day(s)" if n else "no data to check"
        res["rule_met_days"], res["rule_applicable_days"] = met, n
    res["summary"] = res.get("rule_check") or res["self_report"]
    return res
