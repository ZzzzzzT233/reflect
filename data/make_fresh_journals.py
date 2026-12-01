"""FRESH test journals for the final evaluation, made after the rules were frozen (rules-v2).

They differ from data/test_journals on purpose (Abel's and John's midpoint feedback):
  * new seeds and a different, more casual writing style ("crashed around 1:45", "6ish hrs"),
    some entries don't mention sleep at all, so extraction is tested on text it was never tuned on
  * three new situations:
      genuine      a real recurring pattern of moderate size: mood is higher on exercise days
      coincidence  two late nights happen to land on low days, nothing else connects them
      too_few      a striking 3-of-3 pattern, but only 6 entries in total

Expected behaviour (stored in each file under "expected"):
  genuine      report activity:exercise (either evidence level), cite only exercise days
  coincidence  no "fairly clear" relationship; an "early sign" is tolerated but counted
  too_few      evidence "not_enough", no pattern at all

    python data/make_fresh_journals.py            # seeds 201-203 -> data/fresh_journals/
    python data/make_fresh_journals.py --seeds 5
"""
import argparse
import json
import random
from datetime import date, timedelta
from pathlib import Path

START = date(2026, 12, 7)                     # a Monday, after the rules were frozen
OUT = Path(__file__).resolve().parent / "fresh_journals"
FRIENDS = ["Ana", "Kofi", "Lena", "Raj"]
FAMILY = ["mom", "my brother"]

EXERCISE = ["Lifted at the gym for an hour.", "Went climbing at the bouldering place.", "Did a 30 min jog by the river.",
            "Swam laps after lunch.", "Spin class in the morning."]
OTHER = {
    "studying": ["Problem set grind in the library most of the afternoon.", "Read two papers for seminar.",
                 "Long study block, mostly flashcards."],
    "class": ["Lecture + recitation, standard Tuesday-ish stuff.", "Sat through three classes."],
    "screen_time": ["Lost an hour to youtube.", "Doomscrolled more than I'd like to admit."],
    "chores": ["Laundry, dishes, grocery run.", "Cleaned the apartment finally."],
    "rest": ["Mostly lazed around.", "Took a long nap in the afternoon."],
    "outdoors": ["Walked around the Arboretum for a bit.", "Sat outside in the sun for a while."],
}
MOOD = {-2: ["Honestly an awful day.", "Felt terrible, just wanted the day to end."],
        -1: ["Kind of a meh, low day.", "Felt flat and a bit down."],
        0: ["Normal day, nothing to report.", "Fine. Just fine."],
        1: ["Good day overall!", "Felt pretty good today."],
        2: ["Amazing day, really happy.", "Best I've felt in weeks."]}
EMO = {-2: ["sadness"], -1: ["sadness"], 0: ["neutral"], 1: ["joy"], 2: ["joy"]}


def spoken_time(hhmm: str, r) -> str:
    h, m = map(int, hhmm.split(":"))
    h12 = h % 12 or 12
    ap = "am" if h < 12 else "pm"
    if m == 30 and r.random() < 0.4:
        return "half past midnight" if h == 0 else f"half past {h12}"
    return r.choice([f"{h12}:{m:02d}" if m else f"{h12}", f"{h12}:{m:02d}{ap}" if m else f"{h12}{ap}"])


def sleep_phrase(d, r) -> str:
    t, hrs = spoken_time(d["bedtime"], r), d["sleep_hours"]
    hrs_s = f"{hrs:g}" if hrs != int(hrs) else str(int(hrs))
    return r.choice([f"Crashed around {t}, maybe {hrs_s}ish hrs.", f"Lights out at {t}, got like {hrs_s} hours.",
                     f"In bed ~{t}. Slept {hrs_s}h or so.", f"Fell asleep at {t} and got about {hrs_s} hours."])


def bed(r, late):
    return r.choice(["01:30", "01:45", "02:00", "02:30"]) if late else \
        r.choice(["22:30", "23:00", "23:30", "00:00", "00:15", "00:30"])


def hours(bedtime, r):
    h, m = map(int, bedtime.split(":"))
    t = h + m / 60 + (24 if h < 12 else 0)
    return round(max(4.0, min(9.5, (31.5 - t) + r.choice([-0.5, 0, 0.5]))) * 2) / 2


def make_day(i, r, *, mood, late=False, exercise=False, mention_sleep=True):
    dt = START + timedelta(days=i)
    b = bed(r, late)
    hrs = hours(b, r)                       # drawn once: the text and the gold label must agree
    acts = (["exercise"] if exercise else []) + r.sample(list(OTHER), r.choice([1, 2]))
    people = r.sample(FRIENDS + FAMILY, 1) if r.random() < 0.35 else []
    day = {"date": dt.isoformat(), "bedtime": b if mention_sleep else None,
           "sleep_hours": hrs if mention_sleep else None, "activities": acts, "people": people,
           "mood_score": mood, "_late": late}
    parts = [sleep_phrase({**day, "bedtime": b, "sleep_hours": hrs}, r)] if mention_sleep else []
    for a in acts:
        parts.append(r.choice(EXERCISE) if a == "exercise" else r.choice(OTHER[a]))
    for p in people:
        parts.append(f"Called {p}." if p in FAMILY else f"Got food with {p}.")
    parts.append(r.choice(MOOD[mood]))
    day["text"] = " ".join(parts)
    return day


def gold(d):
    return {"mood_score": d["mood_score"], "emotions": EMO[d["mood_score"]], "sleep_hours": d["sleep_hours"],
            "bedtime": d["bedtime"], "activities": d["activities"], "people": d["people"], "stressors": [],
            "highlights": [], "suggestion_followup": {"mentioned": False, "followed": None, "evidence": ""},
            "risk_flag": False}


def build(kind, seed):
    r = random.Random(f"fresh-{kind}-{seed}")
    days = []
    if kind == "genuine":
        ex_days = set(r.sample(range(21), 8))
        for i in range(21):
            ex = i in ex_days
            mood = r.choice([1, 1, 2, 2, 0]) if ex else r.choice([-1, 0, 0, 1, -1, 0])
            days.append(make_day(i, r, mood=mood, exercise=ex, late=r.random() < 0.15,
                                 mention_sleep=r.random() > 0.15))
        expected = {"must_find": ["activity:exercise"], "allowed_dates": {
            "activity:exercise": [d["date"] for d in days if "exercise" in d["activities"]]},
            "final_evidence": "enough", "no_relationship_patterns": False, "no_clear_relationship": False}
    elif kind == "coincidence":
        late_low = r.sample(range(1, 20), 2)
        other_low = r.sample([i for i in range(21) if i not in late_low], 2)
        for i in range(21):
            if i in late_low:
                days.append(make_day(i, r, mood=-1, late=True))
            elif i in other_low:
                days.append(make_day(i, r, mood=r.choice([-1, -2])))
            else:
                days.append(make_day(i, r, mood=r.choice([0, 0, 1, 1, 2]), exercise=r.random() < 0.3))
        expected = {"must_find": [], "allowed_dates": {}, "final_evidence": "any",
                    "no_relationship_patterns": False, "no_clear_relationship": True}
    elif kind == "too_few":
        for k, i in enumerate([0, 3, 6, 9, 11, 13]):
            late = k < 3
            days.append(make_day(i, r, mood=-2 if late else r.choice([1, 2]), late=late))
        expected = {"must_find": [], "allowed_dates": {}, "final_evidence": "not_enough",
                    "no_relationship_patterns": True, "no_clear_relationship": True}
    else:
        raise ValueError(kind)
    return {"kind": kind, "seed": seed, "rules": "rules-v2, frozen 2026-11-30", "expected": expected,
            "entries": [{"date": d["date"], "text": d["text"], "gold": gold(d)} for d in days]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=3)
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    for kind in ("genuine", "coincidence", "too_few"):
        for s in range(201, 201 + a.seeds):
            j = build(kind, s)
            (OUT / f"{kind}_s{s}.json").write_text(json.dumps(j, indent=1))
            print(f"{kind}_s{s}: {len(j['entries'])} entries")


if __name__ == "__main__":
    main()
