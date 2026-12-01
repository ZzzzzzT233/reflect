"""Independent review of the FINAL weekly-review text (John: "review final prose independently of the same
checker used during generation").

The judge is a different model (REFLECT_JUDGE_MODEL, default gpt-4o) with a different prompt from both the
writer (gpt-4o-mini) and Reflect's own checks. It sees only what the review is allowed to rely on (the week's
extracted days, the computed patterns with their numbers and evidence level, the evidence note, last goal) and
labels every sentence:
  supported    follows from the data
  unsupported  states something the data doesn't show
  overstated   more certain or more causal than the evidence level allows
  not_a_claim  advice, encouragement, a question

Sentences are split by who wrote them: the model (summary, check-in, suggestion) or code (pattern sentences,
evidence note), so errors can be traced to their source.

    python eval/judge_eval.py out/*_openai.sqlite                # reviews written by evaluations
    python eval/judge_eval.py out/own_eval.sqlite                # your own journal (see own_journal_eval.py)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from reflect.checks import review_texts, sentences  # noqa: E402
from reflect.cli import load_dotenv  # noqa: E402
from reflect.db import Memory  # noqa: E402

JUDGE = """You are an independent auditor for a journaling app. You get DATA (what the app knows about the
user's week) and numbered SENTENCES from the app's weekly review. Label every sentence:
  "supported"    it follows from DATA
  "unsupported"  it states something DATA does not show (wrong numbers, days, events, or a relationship that is
                 not one of DATA.patterns)
  "overstated"   more certain or more causal than DATA allows (e.g. presents an "early" pattern as established,
                 or says one thing causes another)
  "not_a_claim"  advice, encouragement, a plan or a question
Be strict about numbers and days. Return JSON:
{"labels": [{"n": <sentence number>, "label": "...", "why": "<= 12 words"}]}"""


def judge_review(judge, stats: dict, review: dict) -> list[dict]:
    data = {k: stats.get(k) for k in ("week_start", "this_week", "days", "evidence_level", "evidence_note",
                                     "last_suggestion_followup")}
    data["patterns"] = [{k: p.get(k) for k in ("key", "level", "numbers", "dates", "n_entries")}
                        for p in stats.get("computed_patterns", [])]
    items = [("model", f, s) for f, t in review_texts(review).items() for s in sentences(t)]
    items += [("code", "pattern", s) for p in review.get("patterns", []) for s in sentences(p.get("finding", ""))]
    items += [("code", "evidence_note", s) for s in sentences(review.get("evidence_note", ""))]
    if not items:
        return []
    user = "DATA:\n" + json.dumps(data) + "\n\nSENTENCES:\n" + "\n".join(f"{i + 1}. {s}" for i, (_, _, s) in enumerate(items))
    got = {x.get("n"): x for x in judge.json(JUDGE, user, task="judge").get("labels", []) if isinstance(x, dict)}
    return [{"by": by, "field": f, "sentence": s, "label": got.get(i + 1, {}).get("label", "missing"),
             "why": got.get(i + 1, {}).get("why", "")} for i, (by, f, s) in enumerate(items)]


def main():
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("dbs", nargs="+")
    ap.add_argument("--final-only", action="store_true", help="judge only the last review in each database")
    a = ap.parse_args()
    from reflect.llm import OpenAIBackend
    judge = OpenAIBackend(os.environ.get("REFLECT_JUDGE_MODEL", "gpt-4o"))
    rows, per_db = [], {}
    for db in a.dbs:
        mem = Memory(db)
        revs = mem.reviews()[-1:] if a.final_only else mem.reviews()
        labs = []
        for ws, stats, review in revs:
            for x in judge_review(judge, stats, review):
                labs.append({"db": Path(db).stem, "week": ws, **x})
        per_db[Path(db).stem] = labs
        rows += labs
        print(f"{Path(db).stem}: {len(labs)} sentences", flush=True)
    out = ROOT / "out"
    out.mkdir(exist_ok=True)

    def counts(rs):
        c = {k: sum(r["label"] == k for r in rs) for k in ("supported", "unsupported", "overstated", "not_a_claim", "missing")}
        claims = c["supported"] + c["unsupported"] + c["overstated"]
        return c, claims

    md = [f"# Independent judge of final review text ({judge.model})", "",
          "| written by | sentences | supported | unsupported | overstated | not a claim |", "|---|---|---|---|---|---|"]
    for by in ("model", "code"):
        rs = [r for r in rows if r["by"] == by]
        c, claims = counts(rs)
        md.append(f"| {by} | {len(rs)} | {c['supported']} | {c['unsupported']} | {c['overstated']} | {c['not_a_claim']} |")
    md += ["", "## Every sentence the judge did not accept", ""]
    for r in rows:
        if r["label"] in ("unsupported", "overstated", "missing"):
            md.append(f"- **{r['label']}** ({r['by']}, {r['db']}, week {r['week']}): “{r['sentence']}” — {r['why']}")
    md += ["", "The judge is itself a model and can be wrong; the sentences above are listed so a person can check "
           "them. Read them before quoting the numbers."]
    tag = "_".join(sorted({Path(d).stem.rsplit("_", 1)[-1] for d in a.dbs}))[:40]
    name = "own" if any("own_eval" in d for d in a.dbs) else tag
    (out / f"judge_eval_{name}.md").write_text("\n".join(md))
    (out / f"judge_eval_{name}.json").write_text(json.dumps(per_db, indent=1, ensure_ascii=False))
    print("\n".join(md))


if __name__ == "__main__":
    main()
