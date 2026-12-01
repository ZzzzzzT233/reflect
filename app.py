"""Reflect web app.

  streamlit run app.py              your own journal  (reflect.sqlite + api_log.jsonl, never uploaded)
  streamlit run app.py -- --demo    demo mode: synthetic test journal in a separate database
"""
import json
import os
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from reflect.agent import Reflect, week_start
from reflect.cli import ROOT, load_dotenv, review_md
from reflect.db import Memory
from reflect.importer import parse_entries
from reflect.llm import LLMError, get_backend
from reflect.privacy import LoggedBackend, forget_day, read_log, wipe

load_dotenv()
DEMO = "--demo" in sys.argv or os.environ.get("REFLECT_DEMO") == "1"
BACKEND = os.environ.get("REFLECT_BACKEND", "openai")
if DEMO:
    (ROOT / "out").mkdir(exist_ok=True)
    DB, LOG = ROOT / "out" / "demo_app.sqlite", ROOT / "out" / "demo_api_log.jsonl"
else:
    DB = Path(os.environ.get("REFLECT_DB", ROOT / "reflect.sqlite"))
    LOG = DB.with_name("api_log.jsonl")
DEMO_FILE = ROOT / "data" / "demo_journal.json"

st.set_page_config(page_title="Reflect" + (" (demo)" if DEMO else ""), page_icon="📓", layout="centered")


@st.cache_resource
def get_agent(db: str, log: str, demo: bool):
    gold = None
    if BACKEND == "mock":
        gold = {e["date"]: e["gold"] for e in json.loads(DEMO_FILE.read_text())}
    return Reflect(Memory(db), LoggedBackend(get_backend(BACKEND, gold), log))


try:
    agent = get_agent(str(DB), str(LOG), DEMO)
except LLMError as e:
    st.error(str(e))
    st.stop()

st.title("📓 Reflect")
st.caption("An AI journal coach that remembers you" + (" · ⚠️ mock backend" if BACKEND == "mock" else ""))
if DEMO:
    st.error("**DEMO MODE**: this shows a synthetic test journal (a fictional student). "
             "No real entries are loaded, and your own journal is not touched.")

tab_today, tab_trends, tab_review, tab_label, tab_privacy = st.tabs(
    ["Today", "Trends", "Weekly review", "Label", "Privacy"])

# ------------------------------------------------------------------ Today
with tab_today:
    sugg = agent.mem.active_suggestion()
    if sugg:
        st.info(f"**This week’s goal:** {sugg['text']}")
    d = st.date_input("Date", value=date.today(), max_value=date.today()).isoformat()
    existing = agent.mem.entry(d)
    if existing:
        st.caption("You already wrote this day. Saving replaces it.")
    text = st.text_area("How was your day? When did you go to bed, how did you sleep, who did you see?",
                        value=existing or "", height=180, key=f"text_{d}")
    if st.button("Save entry", type="primary", disabled=not text.strip()):
        with st.spinner("Reading your entry…"):
            x, q = agent.add_entry(d, text.strip())
        st.session_state["last"] = {"date": d, "x": x, "q": q}

    last = st.session_state.get("last")
    if last and last["date"] == d:
        x = last["x"]
        st.success(f"Saved. Mood {x['mood_score']:+d} · {', '.join(x['emotions'])} · "
                   f"sleep {x.get('sleep_hours')}h · bed {x.get('bedtime')} · "
                   f"{', '.join(x['activities']) or 'no activities'}")
        if x.get("risk_flag"):
            st.warning("It sounds like today was really hard. Please consider reaching out to someone "
                       "you trust or a counselor. You don’t have to handle it alone.")
        if last["q"]:
            st.markdown(f"🤖 **Reflect asks:** {last['q']}")
            ans = st.text_input("Your answer (optional)", key=f"ans_{d}")
            if st.button("Add answer", disabled=not ans.strip()):
                with st.spinner("Updating your entry…"):
                    new_text = (agent.mem.entry(d) or "") + f"\n\n(Reflect asked: {last['q']}) {ans.strip()}"
                    x, _ = agent.add_entry(d, new_text)
                st.session_state["last"] = {"date": d, "x": x, "q": None}
                st.rerun()

    ex = agent.mem.extractions()
    if ex:
        st.divider()
        st.subheader("Recent days")
        rows = [{"date": k, "mood": v["mood_score"], "sleep (h)": v.get("sleep_hours"),
                 "bed": v.get("bedtime"), "activities": ", ".join(v["activities"])}
                for k, v in sorted(ex.items(), reverse=True)[:7]]
        st.dataframe(pd.DataFrame(rows), hide_index=True)
        st.caption(f"{len(ex)} entries so far. Pick an earlier date above to fill in a day you missed.")

    if not DEMO:
        with st.expander("Import entries written somewhere else"):
            st.caption("Paste your notes. Start each entry with its date on its own line or at the start of the "
                       "line, e.g. `2026-11-18:` or `11/18` or `Nov 18`. Each imported entry is read by the model.")
            pasted = st.text_area("Entries to import", height=200, key="import_text")
            found = parse_entries(pasted) if pasted.strip() else {}
            if found:
                existing = set(agent.mem.entries())
                overlap = sorted(set(found) & existing)
                st.write(f"Found **{len(found)}** entries: {', '.join(sorted(found))}")
                replace = st.checkbox(f"Replace the {len(overlap)} day(s) I already wrote", value=False) if overlap else False
                todo = {d: t for d, t in found.items() if replace or d not in existing}
                if st.button(f"Import {len(todo)} entries", disabled=not todo):
                    bar = st.progress(0.0)
                    for i, (d, t) in enumerate(sorted(todo.items())):
                        agent.add_entry(d, t)
                        bar.progress((i + 1) / len(todo))
                    st.session_state["flash_today"] = f"Imported {len(todo)} entries."
                    st.rerun()
        if st.session_state.get("flash_today"):
            st.success(st.session_state.pop("flash_today"))

    if DEMO:
        with st.expander("Load the 3-week demo journal"):
            st.write("Runs the extractor on 21 synthetic entries (about 30 model calls).")
            if st.button("Import demo entries"):
                with st.spinner("Reading 21 entries…"):
                    for e in json.loads(DEMO_FILE.read_text()):
                        agent.add_entry(e["date"], e["text"])
                st.success("Imported 21 entries.")
                st.rerun()

# ------------------------------------------------------------------ Trends
with tab_trends:
    ex = agent.mem.extractions()
    if not ex:
        st.write("No entries yet.")
    else:
        df = pd.DataFrame([{"date": k, "mood": v["mood_score"], "sleep_hours": v.get("sleep_hours")}
                           for k, v in ex.items()]).set_index("date")
        st.subheader("Mood (−2 to +2)")
        st.line_chart(df["mood"])
        st.subheader("Sleep (hours)")
        st.bar_chart(df["sleep_hours"])

# ------------------------------------------------------------------ Weekly review
with tab_review:
    ex = agent.mem.extractions()
    weeks = sorted({week_start(k) for k in ex}, reverse=True)
    if not weeks:
        st.write("Write a few entries first.")
    else:
        ws = st.selectbox("Week starting", weeks)
        if st.button("Generate weekly review", type="primary"):
            with st.spinner("Looking for patterns…"):
                stats, review = agent.weekly_review(ws)
            st.markdown(review_md(ws, stats, review))
    for ws, stats, review in reversed(agent.mem.reviews()):
        with st.expander(f"Past review: week of {ws}"):
            st.markdown(review_md(ws, stats, review))

# ------------------------------------------------------------------ Label
with tab_label:
    st.markdown("**Label your own entries.** For each entry, write down what *you* know is true. Reflect’s own "
                "reading is **not shown here**, so it can’t sway you. These labels are used to measure how well "
                "Reflect reads real entries (`eval/own_journal_eval.py`). They stay on this computer.")
    entries = agent.mem.entries()
    labels = agent.mem.labels()
    if not entries:
        st.write("No entries yet.")
    else:
        st.progress(len(labels) / len(entries), text=f"{len(labels)} of {len(entries)} entries labeled")
        todo = [d for d in sorted(entries) if d not in labels]
        pick_from = todo or sorted(entries)
        d = st.selectbox("Entry", pick_from, format_func=lambda x: x + ("" if x in labels else "  (not labeled)"),
                         key="label_day")
        st.info(entries[d])
        old = labels.get(d, {})
        moods = ["not sure", -2, -1, 0, 1, 2]
        c1, c2, c3 = st.columns(3)
        mood = c1.selectbox("Mood that day (−2 very bad … +2 very good)", moods,
                            index=moods.index(old["mood_score"]) if old.get("mood_score") is not None else 0,
                            key=f"lm_{d}")
        sleep = c2.text_input("Hours slept the night before (blank = not in the entry)",
                              value="" if old.get("sleep_hours") is None else f"{old['sleep_hours']:g}", key=f"ls_{d}")
        bed = c3.text_input("Bedtime the night before, HH:MM 24h (blank = not in the entry)",
                            value=old.get("bedtime") or "", key=f"lb_{d}")
        st.caption("Label what the entry says (or clearly implies). If the entry doesn’t mention sleep, leave it blank "
                   "even if you remember: Reflect only sees the text.")
        err = None
        try:
            sleep_v = float(sleep) if sleep.strip() else None
        except ValueError:
            err = "Hours slept must be a number, like 6.5"
        bed_v = bed.strip() or None
        if bed_v and not (len(bed_v) == 5 and bed_v[2] == ":" and bed_v.replace(":", "").isdigit()):
            err = "Bedtime must look like 23:30 or 01:15"
        if err:
            st.warning(err)
        if st.button("Save label", type="primary", disabled=bool(err)):
            agent.mem.save_label(d, None if mood == "not sure" else int(mood), sleep_v, bed_v)
            st.rerun()

# ------------------------------------------------------------------ Privacy
with tab_privacy:
    if st.session_state.get("flash"):
        st.success(st.session_state.pop("flash"))
    st.subheader("Where your data is")
    st.markdown(
        f"- **Entries, extracted data, reviews, goals, your labels**: one file on this computer, `{DB.name}`.\n"
        f"- **Log of everything sent to the model**: `{LOG.name}`, also on this computer.\n"
        "- Both are listed in `.gitignore`, so they are never pushed to GitHub.\n"
        f"- {'This is the **demo** database. Your own journal is in a different file.' if DEMO else 'Demo mode uses a different database, so a demo never shows these entries.'}")
    st.subheader("What is sent to the model API")
    st.markdown(
        "| call | what is sent |\n|---|---|\n"
        "| `extract:<date>` | the text of that day’s entry, its date, and the text of the current goal |\n"
        "| `question:<date>` | that day’s extracted fields (mood, sleep, activities…), **not** the text |\n"
        "| `review:<week>` | the week’s extracted fields and statistics, **not** the text |\n")

    log = read_log(LOG)
    st.subheader(f"API log ({len(log)} calls)")
    if log:
        st.dataframe(pd.DataFrame([{k: r[k] for k in ("time", "task", "model", "chars_sent")} for r in log[::-1]]),
                     hide_index=True)
        with st.expander("Show exactly what was sent (last 10 calls)"):
            for r in log[::-1][:10]:
                st.caption(f"{r['time']} · {r['task']} · {r['chars_sent']} characters")
                st.code(r["sent"][:3000] + ("…" if len(r["sent"]) > 3000 else ""), language=None)
    else:
        st.caption("Nothing has been sent yet.")

    st.subheader("Delete data")
    dates = sorted(agent.mem.extractions(), reverse=True)
    if dates:
        day = st.selectbox("Delete one day", dates)
        sure = st.checkbox(f"Yes, delete {day}: the entry, its label, every review from that week on, the goals "
                           f"those reviews set, and the API-log lines that carried it")
        if st.button("Delete this day", disabled=not sure):
            res = forget_day(agent.mem, LOG, day)
            st.session_state.pop("last", None)
            st.session_state["flash"] = (f"Deleted {day}: {res['entries']} entry, {res['labels']} label, "
                                         f"{res['reviews']} review(s), {res['goals']} goal(s), {res['log_lines']} log lines.")
            st.rerun()
    confirm = st.text_input("Delete EVERYTHING in this database and the API log. Type DELETE to confirm.")
    if st.button("Delete everything", disabled=confirm != "DELETE"):
        res = wipe(agent.mem, LOG)
        st.session_state.pop("last", None)
        st.session_state["flash"] = (f"Deleted {res['entries']} entries, {res['reviews']} reviews, "
                                     f"{res['suggestions']} goals, {res['labels']} labels and {res['log_lines']} log lines.")
        st.rerun()
