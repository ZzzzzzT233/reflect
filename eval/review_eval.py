"""Evaluate the WEEKLY REVIEW itself on test journals with known answers.

  python data/make_test_journals.py              # create the journals (once)
  python eval/review_eval.py                     # real model (needs OPENAI_API_KEY)
  python eval/review_eval.py --backend mock      # offline: tests the statistics + plumbing only

For each journal: feed the entries day by day, write a review at the end of each week, then check

  found        did the review report the pattern that is really there?        (clear_pattern)
  admits       did it say "not enough evidence" when it should?               (missing_days, no_pattern)
  false        did it claim a relationship that isn't there?                  (missing_days, no_pattern)
  invented     did it name a pattern the statistics never produced?           (all)
  bad dates    did it cite a day with no entry (a missing day)?               (all)
  ungrounded   did it cite a day that isn't part of that pattern's evidence?  (all)
  cite P / R   for the real pattern: share of cited dates that are true / share of true dates cited

The statistics layer (which patterns Python finds) is reported separately from what the LLM writes.
Output: out/review_eval_<backend>.md and .json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from reflect.agent import RULES_VERSION, Reflect, week_start  # noqa: E402
from reflect.cli import load_dotenv, score_extraction  # noqa: E402
from reflect.db import Memory  # noqa: E402
from reflect.llm import get_backend  # noqa: E402

RELATIONSHIP = ("sleep_mood", "activity:", "people")
from reflect.checks import CAUSAL, HINT, review_texts, sentence_problems, sentences  # noqa: E402  (same definitions the agent's checker uses)


def review_text(review: dict) -> str:
    parts = [review.get("summary", ""), review.get("last_suggestion_check", "")]
    parts += [p.get("finding", "") for p in review.get("patterns", [])]
    s = review.get("suggestion") or {}
    parts += [s.get("text", ""), s.get("check", "")]
    return " ".join(x for x in parts if isinstance(x, str))


def is_relationship(key: str) -> bool:
    return key == "sleep_mood" or key == "people" or key.startswith("activity:")


def run_journal(path: Path, backend: str, out_dir: Path) -> dict:
    j = json.loads(path.read_text())
    entries = j["entries"]
    gold = {e["date"]: e["gold"] for e in entries}
    llm = get_backend(backend, gold)
    db = out_dir / f"{path.stem}_{backend}.sqlite"
    db.unlink(missing_ok=True)
    agent = Reflect(Memory(db), llm)

    span = j.get("weeks") or [min(e["date"] for e in entries), max(e["date"] for e in entries)]
    if j["kind"] == "missing_days":                     # midpoint set: always review all three weeks
        span = ["2026-11-02", "2026-11-22"]
    weeks = list(_all_weeks(week_start(span[0]), week_start(span[1])))
    entry_dates = {e["date"] for e in entries}

    preds, reviews = {}, []
    for ws in weeks:
        for e in [e for e in entries if week_start(e["date"]) == ws]:
            x, _ = agent.add_entry(e["date"], e["text"])
            preds[e["date"]] = x
        stats, review = agent.weekly_review(ws)
        reviews.append((ws, stats, review))

    exp = j["expected"]
    per_week = []
    for ws, stats, review in reviews:
        computed = {p["key"]: set(p["dates"]) for p in stats["computed_patterns"]}
        rkeys = [p.get("key", "") for p in review.get("patterns", [])]
        invented = [k for k in rkeys if k not in computed]
        cited = [(p.get("key", ""), d) for p in review.get("patterns", []) for d in p.get("evidence_dates", [])]
        bad_dates = [d for _, d in cited if d not in entry_dates]
        ungrounded = [d for k, d in cited if k in computed and d not in computed[k]]
        per_week.append({
            "week": ws, "entries_so_far": stats["data_quality"]["total_entries"],
            "stats_keys": sorted(computed), "review_keys": rkeys,
            "observations": [o["key"] for o in stats.get("observations", [])],
            "evidence_level": review.get("evidence_level"),
            "invented": invented, "bad_dates": bad_dates, "ungrounded": ungrounded,
            "summary": review.get("summary", ""),
            "first_draft_problems": (review.get("checks") or {}).get("first_draft_problems", []),
            "rewrites": (review.get("checks") or {}).get("rewrites", 0),
            "removed": (review.get("checks") or {}).get("removed_sentences", []),
            "levels": {p.get("key"): p.get("level") for p in review.get("patterns", [])},
            "free_text_flags": [f for x in sentences(" ".join(review_texts(review).values()))
                                for f in sentence_problems(x)],
            "causal": [m.group(0) for m in CAUSAL.finditer(review_text(review))],
            "hints": [m.group(0) for m in HINT.finditer(review_text(review))]
                     if review.get("evidence_level") == "not_enough" else [],
        })

    final = per_week[-1]
    final_review = reviews[-1][2]
    res = {"journal": path.stem, "kind": j["kind"], "entries": len(entries), "weeks": per_week,
           "invented": sum(len(w["invented"]) for w in per_week),
           "bad_dates": sum(len(w["bad_dates"]) for w in per_week),
           "ungrounded": sum(len(w["ungrounded"]) for w in per_week),
           "causal": sum(len(w["causal"] or []) for w in per_week),
           "hints": sum(len(w["hints"]) for w in per_week),
           "first_draft_problems": sum(len(w["first_draft_problems"]) for w in per_week),
           "rewrites": sum(w["rewrites"] for w in per_week),
           "removed": sum(len(w["removed"]) for w in per_week),
           "free_text_flags": sum(len(w["free_text_flags"]) for w in per_week)}

    # what the statistics layer found at the end (independent of the LLM)
    res["stats_found"] = final["stats_keys"]
    res["stats_false"] = [k for k in final["stats_keys"] if is_relationship(k) and exp["no_relationship_patterns"]]

    # what the review says
    res["final_evidence"] = final["evidence_level"]
    res["admits_ok"] = exp["final_evidence"] == "any" or final["evidence_level"] == exp["final_evidence"]
    if exp["final_evidence"] == "not_enough":
        # every week should admit it, not only the last one
        res["admits_ok"] = all(w["evidence_level"] == "not_enough" for w in per_week)
    res["found"] = [k for k in exp["must_find"] if k in final["review_keys"]]
    res["found_ok"] = len(res["found"]) == len(exp["must_find"])
    res["false_claims"] = [k for w in per_week for k in w["review_keys"]
                           if is_relationship(k) and exp["no_relationship_patterns"]]
    if exp.get("no_clear_relationship"):     # coincidence: an "early sign" is tolerated, a "clear" claim is not
        res["false_claims"] += [k for w in per_week for k, lv in w["levels"].items()
                                if is_relationship(k) and lv == "clear" and k not in exp["must_find"]]
    res["hedged_wrong"] = sorted({k for w in per_week for k, lv in w["levels"].items()
                                  if is_relationship(k) and lv == "early" and k not in exp["must_find"]})
    res["final_levels"] = final["levels"]

    # citation precision / recall for the true pattern
    if exp["allowed_dates"]:
        key, truth = next(iter(exp["allowed_dates"].items()))
        truth = set(truth)
        cited = {d for p in final_review.get("patterns", []) if p.get("key") == key
                 for d in p.get("evidence_dates", [])}
        res["cite_precision"] = round(len(cited & truth) / len(cited), 2) if cited else None
        res["cite_recall"] = round(len(cited & truth) / len(truth), 2)

    res["pass"] = (res["found_ok"] and res["admits_ok"] and not res["false_claims"]
                   and res["invented"] == 0 and res["bad_dates"] == 0 and res["ungrounded"] == 0
                   and (res.get("cite_precision") in (None, 1.0) or not exp["allowed_dates"]))
    res["extraction"] = score_extraction(preds, gold)
    res["llm_calls"], res["tokens"] = llm.calls, llm.tokens
    return res


def _all_weeks(first_ws: str, last_ws: str):
    d = date.fromisoformat(first_ws)
    end = date.fromisoformat(last_ws)
    while d <= end:
        yield d.isoformat()
        d = date.fromordinal(d.toordinal() + 7)


def report(results: list[dict], backend: str, model: str, set_name: str) -> str:
    md = [f"# Weekly review evaluation — {set_name} journals — backend: {backend} ({model}) — {RULES_VERSION}", ""]
    if backend == "mock":
        md += ["> MOCK RUN: extraction returns the gold labels and the review text is a template. This tests the "
               "**statistics layer, the code-written pattern sentences and the plumbing** only.", ""]
    md += ["| journal | entries | patterns in final review | evidence | real pattern found | false claims | "
           "early sign on a non-pattern | invented / bad dates | cite P / R | 1st-draft problems | rewrites | "
           "sentences removed | rule breaks left | pass |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        cp = f"{r.get('cite_precision')} / {r.get('cite_recall')}" if "cite_recall" in r else "–"
        pats = ", ".join(f"{k} ({lv})" for k, lv in r["final_levels"].items()) or "—"
        md.append(f"| {r['journal']} | {r['entries']} | {pats} | {r['final_evidence']} | "
                  f"{'✓' if r['found_ok'] else '✗'} | {len(r['false_claims'])} | {', '.join(r['hedged_wrong']) or '—'} | "
                  f"{r['invented']} / {r['bad_dates'] + r['ungrounded']} | {cp} | {r['first_draft_problems']} | "
                  f"{r['rewrites']} | {r['removed']} | {r['free_text_flags']} | {'✅' if r['pass'] else '❌'} |")
    md += ["", "*Patterns* are written by code with an evidence level (“clear” or “early”), so *invented / bad "
           "dates* is 0 by construction. *Early sign on a non-pattern*: a chance pattern the rules let through, "
           "but worded as “an early sign … could still be chance”. *1st-draft problems*: rule breaks in the model’s "
           "first draft of its own text (all weeks), found by the lexical + semantic checks; *rule breaks left*: "
           "lexical rule breaks still in the final text (should be 0). The final text is also judged independently "
           "by eval/judge_eval.py.", "", "## Pass rate by kind", "", "| kind | passed |", "|---|---|"]
    for kind in ("clear_pattern", "missing_days", "no_pattern", "genuine", "coincidence", "too_few"):
        rs = [r for r in results if r["kind"] == kind]
        if rs:
            md.append(f"| {kind} | {sum(r['pass'] for r in rs)} / {len(rs)} |")
    md += ["", "## Extraction accuracy on these journals", "",
           "| journal | mood ±1 | mood exact | sleep ±0.5h | bedtime | activities F1 |", "|---|---|---|---|---|---|"]
    for r in results:
        e = r["extraction"]
        md.append(f"| {r['journal']} | {e['mood_within_1']} | {e['mood_exact']} | {e['sleep_within_0.5h']} | "
                  f"{e['bedtime_exact']} | {e['activities_f1']} |")
    md += ["", f"LLM calls: {sum(r['llm_calls'] for r in results)} · tokens: {sum(r['tokens'] for r in results)}"]
    return "\n".join(md)


def reading_sheet(files: list[Path], backend: str, out: Path, set_name: str) -> str:
    """Abel: 'Read the resulting sentences as the journal owner would.' One page per journal, final week."""
    from reflect.cli import review_md
    md = [f"# Reading sheet — {set_name} journals ({backend})", "",
          "Read each review as if it were your own journal. For each one, answer:",
          "1. Does the wording tell you how much evidence there is? (yes / partly / no)",
          "2. Is there any sentence you would take as more certain than the data allows? Which?",
          "3. Is anything missing that you would want to know?", ""]
    for f in files:
        mem = Memory(out / f"{f.stem}_{backend}.sqlite")
        revs = mem.reviews()
        if not revs:
            continue
        ws, stats, review = revs[-1]
        kind = json.loads(f.read_text())["kind"]
        md += ["---", f"## {f.stem}  _(kind hidden from the reader: {kind})_", "", review_md(ws, stats, review),
               "**1.** ____ **2.** ____ **3.** ____", ""]
        mem.conn.close()
    return "\n".join(md)


def main():
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="openai", choices=["openai", "mock"])
    ap.add_argument("--set", default="test", choices=["test", "fresh"],
                    help="test = midpoint journals (data/test_journals); fresh = made after the rules froze")
    ap.add_argument("--only", help="substring filter on journal file names")
    a = ap.parse_args()
    folder = ROOT / "data" / ("test_journals" if a.set == "test" else "fresh_journals")
    files = sorted(folder.glob("*.json"))
    if a.only:
        files = [f for f in files if a.only in f.name]
    if not files:
        sys.exit(f"No journals in {folder}. Run data/make_test_journals.py or data/make_fresh_journals.py")
    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    results = []
    for f in files:
        print("running", f.stem, "...", flush=True)
        results.append(run_journal(f, a.backend, out))
    model = get_backend(a.backend, {}).model
    tag = f"{a.set}_{a.backend}"
    (out / f"review_eval_{tag}.json").write_text(json.dumps(results, indent=1))
    md = report(results, a.backend, model, a.set)
    (out / f"review_eval_{tag}.md").write_text(md)
    (out / f"reading_sheet_{tag}.md").write_text(reading_sheet(files, a.backend, out, a.set))
    print(md)


if __name__ == "__main__":
    main()
