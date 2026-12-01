"""Offline tests (no API key): scrub fallback, deletion, importer, evidence wording.

    python tests/test_core.py          # or: python -m pytest tests
"""
from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from reflect.agent import Reflect, find_patterns, render_finding  # noqa: E402
from reflect.checks import CAUSAL, HINT, find_problems, scrub, sentence_problems, sentences  # noqa: E402
from reflect.db import Memory  # noqa: E402
from reflect.importer import parse_entries  # noqa: E402
from reflect.llm import MockBackend  # noqa: E402
from reflect.privacy import LoggedBackend, forget_day, read_log, wipe  # noqa: E402

DEMO = json.loads((ROOT / "data" / "demo_journal.json").read_text())
STATS_ENOUGH = {"evidence_level": "enough", "this_week": {"entries": 7, "avg_mood": 0.4, "avg_sleep": 7.1},
                "last_suggestion_followup": {"suggestion": "In bed by 00:30 on weeknights.",
                                             "rule_check": "met on 3 of 5 applicable day(s)"}}
STATS_NOT_ENOUGH = {**STATS_ENOUGH, "evidence_level": "not_enough"}


def _all_text(review: dict) -> str:
    s = review.get("suggestion") or {}
    return " ".join([review.get("summary", ""), review.get("last_suggestion_check", ""),
                     s.get("text", ""), s.get("check", "")])


# ---------------------------------------------------------------- scrub
def test_scrub_never_restores_rejected_text():
    """Every sentence breaks a rule, so every field is emptied. Fallbacks must be code text, and no
    rejected sentence may come back (the midpoint bug: an empty cleaned finding restored the original)."""
    bad = {"summary": "Your late nights caused the low mood. Exercise boosts your energy.",
           "last_suggestion_check": "Going to bed earlier helped you feel better.",
           "suggestion": {"text": "Sleep more because of how it is linked to mood.",
                          "check": "Staying up late left you feeling drained.", "rule": {"type": "none"}}}
    for stats in (STATS_ENOUGH, STATS_NOT_ENOUGH):
        cleaned, removed = scrub(bad, stats)
        assert len(removed) == 5, removed
        text = _all_text(cleaned)
        for r in removed:
            assert r not in text, r
        assert not CAUSAL.search(text) and not HINT.search(text)
        assert all(not sentence_problems(s) for s in sentences(text)), text
        assert cleaned["summary"].startswith("This week you wrote 7 entries")
        assert cleaned["suggestion"]["text"]          # never empty
        assert find_problems(cleaned, stats) == []


def test_scrub_keeps_good_sentences():
    ok = {"summary": "You wrote 7 entries this week. Tuesday was your best day.",
          "last_suggestion_check": "You were in bed by 00:30 on three weeknights.",
          "suggestion": {"text": "Write down your bedtime every day.", "check": "every entry has a bedtime"}}
    cleaned, removed = scrub(ok, STATS_ENOUGH)
    assert removed == [] and cleaned["summary"] == ok["summary"]


class _IdiomBackend(MockBackend):
    """Review drafts always contain an idiom the lexical rules miss; the semantic check flags it."""
    IDIOM = "Getting to bed early paid off with a brighter mood."

    def json(self, system, user, task=""):
        if task.startswith("review"):
            r = super().json(system, user, task)
            r["summary"] = r["summary"] + " " + self.IDIOM
            return r
        if task == "check":
            items = [l.split(". ", 1)[1] for l in user.splitlines() if ". " in l]
            return {"flagged": [{"n": i + 1, "connecting_words": "paid off"} for i, s in enumerate(items) if s == self.IDIOM]}
        return super().json(system, user, task)


def test_semantic_layer_removes_paraphrase():
    gold = {e["date"]: e["gold"] for e in DEMO}
    with tempfile.TemporaryDirectory() as t:
        agent = Reflect(Memory(Path(t) / "t.sqlite"), _IdiomBackend(gold))
        for e in DEMO[:14]:
            agent.add_entry(e["date"], e["text"])
        _, review = agent.weekly_review("2026-10-12")
        assert sentence_problems(_IdiomBackend.IDIOM) == []          # lexical layers miss it
        assert _IdiomBackend.IDIOM not in review["summary"]           # semantic layer + scrub remove it
        c = review["checks"]
        assert c["rewrites"] == 2 and _IdiomBackend.IDIOM in c["removed_sentences"] and c["final_problems"] == []


# ---------------------------------------------------------------- deletion
def _journal_with_everything(tmp: Path):
    gold = {e["date"]: e["gold"] for e in DEMO}
    mem, log = Memory(tmp / "t.sqlite"), tmp / "log.jsonl"
    agent = Reflect(mem, LoggedBackend(MockBackend(gold), log))
    for e in DEMO:
        agent.add_entry(e["date"], e["text"])
        if e["date"] in ("2026-10-11", "2026-10-18", "2026-10-25"):
            agent.weekly_review({"2026-10-11": "2026-10-05", "2026-10-18": "2026-10-12",
                                 "2026-10-25": "2026-10-19"}[e["date"]])
    for e in DEMO[:10]:
        mem.save_label(e["date"], e["gold"]["mood_score"], e["gold"]["sleep_hours"], e["gold"]["bedtime"])
    return agent, mem, log


def _db_bytes(path: Path) -> bytes:
    return path.read_bytes()


def test_forget_day_removes_everything_derived():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        agent, mem, log = _journal_with_everything(tmp)
        d = "2026-10-13"                          # week 2: its own review, week 3's review and both goals depend on it
        text = mem.entry(d)
        goals_before = [g for (g,) in mem.conn.execute("SELECT text FROM suggestions WHERE week_start >= '2026-10-12'")]
        assert goals_before and mem.labels().get(d)
        res = forget_day(mem, log, d)
        c = mem.conn
        assert res["entries"] == 1 and res["labels"] == 1 and res["reviews"] >= 2 and res["goals"] >= 2
        assert c.execute("SELECT COUNT(*) FROM entries WHERE date=?", (d,)).fetchone()[0] == 0
        assert c.execute("SELECT COUNT(*) FROM extractions WHERE date=?", (d,)).fetchone()[0] == 0
        assert c.execute("SELECT COUNT(*) FROM labels WHERE date=?", (d,)).fetchone()[0] == 0
        for table, col in (("reviews", "stats"), ("reviews", "review"), ("suggestions", "text")):
            assert c.execute(f"SELECT COUNT(*) FROM {table} WHERE {col} LIKE ?", (f"%{d}%",)).fetchone()[0] == 0
        assert c.execute("SELECT COUNT(*) FROM reviews WHERE week_start >= '2026-10-12'").fetchone()[0] == 0
        assert c.execute("SELECT COUNT(*) FROM suggestions WHERE week_start >= '2026-10-12'").fetchone()[0] == 0
        # the earlier week is untouched
        assert c.execute("SELECT COUNT(*) FROM reviews WHERE week_start = '2026-10-05'").fetchone()[0] == 1
        # API log: no line carries the day's text or date, and deleted goals are redacted
        raw_log = log.read_text()
        assert text not in raw_log and d not in raw_log
        for g in goals_before:
            assert g not in raw_log
        # the database file itself (after VACUUM) no longer holds the text anywhere
        mem.conn.close()
        assert text.encode() not in _db_bytes(tmp / "t.sqlite")


def test_wipe_removes_everything():
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        agent, mem, log = _journal_with_everything(tmp)
        texts = [e["text"] for e in DEMO]
        res = wipe(mem, log)
        assert res["entries"] == 21 and res["labels"] == 10
        for table in ("entries", "extractions", "reviews", "suggestions", "labels"):
            assert mem.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
        assert not log.exists() and read_log(log) == []
        mem.conn.close()
        raw = _db_bytes(tmp / "t.sqlite")
        assert not any(tx.encode() in raw for tx in texts)


# ---------------------------------------------------------------- importer
def test_importer():
    t = "notes\n2026-11-18: Slept around 1am.\nLong day.\n11/19\nBed at 11:30.\nNov 20th - quiet day\n13/45 nope"
    got = parse_entries(t, 2026)
    assert list(got) == ["2026-11-18", "2026-11-19", "2026-11-20"]
    assert got["2026-11-18"] == "Slept around 1am. Long day."
    assert got["2026-11-20"] == "quiet day 13/45 nope"


# ---------------------------------------------------------------- evidence wording
def test_pattern_wording_follows_evidence():
    h = {e["date"]: e["gold"] for e in DEMO}
    pats = find_patterns(h)
    assert pats, "demo journal should show the planted sleep pattern"
    for p in pats:
        f = render_finding(p)
        if p["level"] == "early":
            assert f.startswith("An early sign") and "could still be chance" in f
        else:
            assert "fairly consistently" in f and "not which one drives the other" in f
        assert f"{p['n_entries']} entries" in f
        assert not CAUSAL.search(f)


if __name__ == "__main__":
    tests = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for fn in tests:
        fn()
        print("PASS", fn.__name__)
    print(f"{len(tests)} tests passed")
