"""Run the complete weekly loop on YOUR OWN journal, without touching it.

Copies reflect.sqlite to out/own_eval.sqlite (your journal and its labels stay as they are), then writes a
weekly review for every week, in order, so each week's goal is checked the next week. Model calls are logged
to out/own_eval_api_log.jsonl. Afterwards:

    python eval/judge_eval.py out/own_eval.sqlite      # independent judge of every review
    python eval/error_sources.py --own                 # extraction vs your labels, patterns, prose

This is one person's journal over a few weeks. It shows what Reflect does on real entries, including weeks with
too little data; it is not evidence that the patterns hold in general.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from reflect.agent import Reflect, week_start  # noqa: E402
from reflect.cli import load_dotenv, review_md  # noqa: E402
from reflect.db import Memory  # noqa: E402
from reflect.llm import get_backend  # noqa: E402
from reflect.privacy import LoggedBackend  # noqa: E402


def main():
    load_dotenv()
    src = ROOT / "reflect.sqlite"
    if not src.exists():
        sys.exit("No reflect.sqlite yet: write or import some entries first.")
    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    dst = out / "own_eval.sqlite"
    dst.unlink(missing_ok=True)
    with sqlite3.connect(src) as a, sqlite3.connect(dst) as b:
        a.backup(b)                                   # consistent copy even if the app is open
    mem = Memory(dst)
    mem.conn.execute("DELETE FROM reviews")
    mem.conn.execute("DELETE FROM suggestions")
    mem.conn.commit()
    entries = mem.entries()
    labels = mem.labels()
    agent = Reflect(mem, LoggedBackend(get_backend("openai"), out / "own_eval_api_log.jsonl"))
    first, last = date.fromisoformat(week_start(min(entries))), date.fromisoformat(week_start(max(entries)))
    md = ["# Reflect on my own journal", "",
          f"{len(entries)} entries from {min(entries)} to {max(entries)}; {len(labels)} labeled by me (blind). "
          "One person, a few weeks: this shows what the system does on real entries, not general findings.", ""]
    ws = first
    while ws <= last:
        stats, review = agent.weekly_review(ws.isoformat())
        md += ["---", review_md(ws.isoformat(), stats, review)]
        print(f"week {ws}: {stats['this_week'].get('entries', 0)} entries, evidence {review['evidence_level']}, "
              f"{len(review['patterns'])} pattern(s)", flush=True)
        ws += timedelta(days=7)
    (out / "own_journal_reviews.md").write_text("\n".join(md))
    print(f"\nWrote out/own_journal_reviews.md ({agent.llm.calls} model calls). Next:\n"
          "  python eval/judge_eval.py out/own_eval.sqlite\n  python eval/error_sources.py --own")


if __name__ == "__main__":
    main()
