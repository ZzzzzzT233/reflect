"""End to end, with error sources reported separately (John: "correct calculations still depend on correctly
extracted inputs; report those error sources separately").

For each journal that has a database from a real run (out/<journal>_openai.sqlite, or out/own_eval.sqlite) and
gold labels (the journal file, or your own labels from the app's Label tab):

  1. extraction   how often the model's reading of each entry differs from the label
  2. patterns     run the SAME frozen statistics twice: on the model's extractions and on the gold labels.
                  Any difference (a pattern missing, extra, or at another evidence level) is caused by
                  extraction errors, not by the statistics.
  3. prose        sentences the independent judge did not accept (from eval/judge_eval.py), split by who
                  wrote them: the model's own text, or the code's pattern sentences

    python eval/error_sources.py --set fresh          # journals in data/fresh_journals
    python eval/error_sources.py --own                # your own journal (after own_journal_eval.py)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from reflect.agent import MIN_ENTRIES, find_patterns  # noqa: E402
from reflect.db import Memory  # noqa: E402

FIELDS = ("mood_score", "sleep_hours", "bedtime")


def extraction_errors(pred: dict, gold: dict) -> dict:
    n = {f: 0 for f in FIELDS}
    wrong = {f: [] for f in FIELDS}
    for d, g in gold.items():
        p = pred.get(d)
        if p is None:
            continue
        for f in FIELDS:
            if f not in g or (f == "mood_score" and g[f] is None):
                continue                                     # not labeled ("not sure")
            n[f] += 1
            gv, pv = g[f], p.get(f)
            if f == "mood_score":
                ok = pv is not None and abs(pv - gv) <= 1
            elif f == "sleep_hours":
                ok = (gv is None and pv is None) or (gv is not None and pv is not None and abs(gv - pv) <= 0.5)
            else:
                ok = (gv or None) == (pv or None)
            if not ok:
                wrong[f].append(f"{d}: model {pv!r}, label {gv!r}")
    return {f: {"labeled": n[f], "wrong": len(wrong[f]), "examples": wrong[f][:5]} for f in FIELDS}


def pattern_diff(pred: dict, gold: dict) -> dict:
    """Same statistics on model extractions vs on gold (gold fields substituted into the model's extraction)."""
    goldish = {d: {**pred[d], **{k: v for k, v in gold.get(d, {}).items() if k in FIELDS and
                                 not (k == "mood_score" and v is None)}} for d in pred}
    run = lambda h: {p["key"]: p["level"] for p in (find_patterns(h) if len(h) >= MIN_ENTRIES else [])}
    a, b = run(pred), run(goldish)
    return {"from_model": a, "from_gold": b,
            "missing": sorted(set(b) - set(a)), "extra": sorted(set(a) - set(b)),
            "level_changed": sorted(k for k in set(a) & set(b) if a[k] != b[k])}


def prose_errors(judge_file: Path, db_stem: str) -> dict | None:
    if not judge_file.exists():
        return None
    rows = json.loads(judge_file.read_text()).get(db_stem)
    if rows is None:
        return None
    bad = lambda by: [r for r in rows if r["by"] == by and r["label"] in ("unsupported", "overstated")]
    return {"model_sentences": sum(r["by"] == "model" for r in rows), "model_bad": len(bad("model")),
            "code_sentences": sum(r["by"] == "code" for r in rows), "code_bad": len(bad("code")),
            "examples": [f"{r['label']} ({r['by']}): {r['sentence']}" for r in bad("model") + bad("code")][:4]}


def analyse(name: str, db: Path, gold: dict, judge_file: Path) -> dict:
    mem = Memory(db)
    pred = mem.extractions()
    mem.conn.close()
    return {"journal": name, "entries": len(pred), "extraction": extraction_errors(pred, gold),
            "patterns": pattern_diff(pred, gold), "prose": prose_errors(judge_file, db.stem)}


def fmt_ext(e: dict) -> str:
    return " · ".join(f"{f.split('_')[0]} {v['wrong']}/{v['labeled']} wrong" for f, v in e.items() if v["labeled"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=["test", "fresh"])
    ap.add_argument("--own", action="store_true")
    ap.add_argument("--backend", default="openai")
    a = ap.parse_args()
    out = ROOT / "out"
    results = []
    if a.set:
        folder = ROOT / "data" / ("test_journals" if a.set == "test" else "fresh_journals")
        judge_file = out / f"judge_eval_{a.backend}.json"
        for f in sorted(folder.glob("*.json")):
            db = out / f"{f.stem}_{a.backend}.sqlite"
            if db.exists():
                gold = {e["date"]: e["gold"] for e in json.loads(f.read_text())["entries"]}
                results.append(analyse(f.stem, db, gold, judge_file))
    if a.own:
        db = out / "own_eval.sqlite"
        if not db.exists():
            sys.exit("Run eval/own_journal_eval.py first.")
        mem = Memory(db)
        gold = mem.labels()
        mem.conn.close()
        results.append(analyse("own journal", db, gold, out / "judge_eval_own.json"))
    if not results:
        sys.exit("Nothing to analyse: run eval/review_eval.py (real model) first.")
    md = ["# Error sources, end to end", "",
          "| journal | 1. extraction errors (labeled entries) | 2. patterns changed by extraction errors | "
          "3. prose the judge rejected: model text | …code text |", "|---|---|---|---|---|"]
    for r in results:
        p = r["patterns"]
        diff = "; ".join(x for x in [f"missing {', '.join(p['missing'])}" if p["missing"] else "",
                                     f"extra {', '.join(p['extra'])}" if p["extra"] else "",
                                     f"level changed {', '.join(p['level_changed'])}" if p["level_changed"] else ""] if x)
        pr = r["prose"]
        mt = f"{pr['model_bad']}/{pr['model_sentences']}" if pr else "run judge_eval.py"
        ct = f"{pr['code_bad']}/{pr['code_sentences']}" if pr else "–"
        md.append(f"| {r['journal']} | {fmt_ext(r['extraction'])} | {diff or 'none'} | {mt} | {ct} |")
    md += ["", "## Details", ""]
    for r in results:
        if r["journal"] == "own journal":          # private: counts only in the shareable summary
            md.append("**own journal**: details (dates, values, sentences) are in out/error_sources_own.json "
                      "and out/judge_eval_own.md, which are not committed.")
            continue
        md.append(f"**{r['journal']}**: patterns from the model’s extractions {r['patterns']['from_model'] or '{}'}, "
                  f"from the labels {r['patterns']['from_gold'] or '{}'}")
        for f, v in r["extraction"].items():
            for ex in v["examples"]:
                md.append(f"- {f}: {ex}")
        if r["prose"]:
            for ex in r["prose"]["examples"]:
                md.append(f"- prose: {ex}")
        md.append("")
    name = "own" if a.own and not a.set else (a.set or "own")
    (out / f"error_sources_{name}.md").write_text("\n".join(md))
    (out / f"error_sources_{name}.json").write_text(json.dumps(results, indent=1, ensure_ascii=False))
    print("\n".join(md))


if __name__ == "__main__":
    main()
