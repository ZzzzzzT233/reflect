"""Privacy controls: a local log of everything sent to the model API, and deleting data.

What leaves the computer (only to the model API, nowhere else):
  extract:<date>     the raw text of that day's entry, its date, and the active goal's text
  question:<date>    that day's EXTRACTED fields (mood, sleep, activities...), not the raw text
  review:<week>      the week's extracted fields + computed statistics, not the raw text
Everything is stored locally: entries and reviews in a SQLite file, and the API log in a JSON-lines
file next to it. Deleting a day removes its entry, its extraction, every saved review that used it, and
the log lines that carried that day's text or data.
"""
from __future__ import annotations

import json
import time
from datetime import date, timedelta
from pathlib import Path


class LoggedBackend:
    """Wraps any backend and appends one JSON line per call: when, which task, what was sent."""

    def __init__(self, inner, log_path: str | Path):
        self.inner = inner
        self.log_path = Path(log_path)

    def __getattr__(self, name):          # name, model, calls, tokens come from the real backend
        return getattr(self.inner, name)

    def json(self, system: str, user: str, task: str = "") -> dict:
        out = self.inner.json(system, user, task)
        rec = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "backend": self.inner.name,
               "model": self.inner.model, "task": task,
               "chars_sent": len(system) + len(user), "sent": user}
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        return out


def read_log(log_path: str | Path) -> list[dict]:
    p = Path(log_path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text(encoding="utf-8").splitlines() if line.strip()]


def _week_start(d: str) -> str:
    x = date.fromisoformat(d)
    return (x - timedelta(days=x.weekday())).isoformat()


def _touches_day(rec: dict, d: str) -> bool:
    """Did this API call carry data from day d? Extract/question calls name the day; a review call
    carries the whole week (and later reviews may include it in history statistics)."""
    t = rec.get("task", "")
    if t in (f"extract:{d}", f"question:{d}"):
        return True
    if t.startswith("review:"):
        return d in rec.get("sent", "")
    return False


def forget_day(mem, log_path: str | Path, d: str) -> dict:
    """Delete one day and everything derived from it:
      - the entry, its extraction and its label
      - every saved review from that week on (each later review's statistics used all history up to it)
      - the goals those reviews set
      - API-log lines that carried that day's text or data, and every review call from that week on
      - the deleted goals' text inside other log lines is replaced with [deleted goal]
    Then VACUUM, so the deleted rows don't stay in the database file's free pages."""
    c = mem.conn
    ws = _week_start(d)
    goals = [g for (g,) in c.execute("SELECT text FROM suggestions WHERE week_start >= ?", (ws,))]
    n_entry = c.execute("DELETE FROM entries WHERE date=?", (d,)).rowcount
    c.execute("DELETE FROM extractions WHERE date=?", (d,))
    n_label = c.execute("DELETE FROM labels WHERE date=?", (d,)).rowcount
    n_rev = c.execute("DELETE FROM reviews WHERE week_start >= ? OR stats LIKE ? OR review LIKE ?",
                      (ws, f"%{d}%", f"%{d}%")).rowcount
    n_goal = c.execute("DELETE FROM suggestions WHERE week_start >= ?", (ws,)).rowcount
    c.commit()
    c.execute("VACUUM")
    recs = read_log(log_path)
    keep = []
    for r in recs:
        t = r.get("task", "")
        if _touches_day(r, d) or (t.startswith("review:") and t.split(":", 1)[1] >= ws):
            continue
        for g in goals:
            if g and g in r.get("sent", ""):
                r["sent"] = r["sent"].replace(g, "[deleted goal]")
        keep.append(r)
    if recs:
        Path(log_path).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in keep), encoding="utf-8")
    return {"entries": n_entry, "labels": n_label, "reviews": n_rev, "goals": n_goal,
            "log_lines": len(recs) - len(keep)}


def wipe(mem, log_path: str | Path) -> dict:
    """Delete everything: all entries, extractions, reviews, goals, labels, and the API log."""
    c = mem.conn
    counts = {t: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("entries", "extractions", "reviews", "suggestions", "labels")}
    for t in counts:
        c.execute(f"DELETE FROM {t}")
    c.commit()
    c.execute("VACUUM")                    # also clear deleted rows from the file itself
    p = Path(log_path)
    counts["log_lines"] = len(read_log(p))
    if p.exists():
        p.unlink()
    return counts
