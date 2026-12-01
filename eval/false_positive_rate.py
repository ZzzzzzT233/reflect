"""How often do the FROZEN statistics rules (rules-v2) claim a pattern that isn't there, and how often do
they find one that is? Follows up Abel's point about the 4/50 false patterns at the midpoint.

Uses gold labels (no model, no API key), so it measures the statistics layer alone.

    python eval/false_positive_rate.py           # 500 journals per kind (a few minutes)
    python eval/false_positive_rate.py --n 100
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "data"))
import make_fresh_journals as fresh  # noqa: E402
import make_test_journals as old  # noqa: E402
from reflect.agent import MIN_ENTRIES, RULES_VERSION, find_patterns  # noqa: E402


def relationship(k: str) -> bool:
    return k == "sleep_mood" or k == "people" or k.startswith("activity:")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return max(0.0, (c - h) / d), min(1.0, (c + h) / d)


def run(kind: str, n: int) -> dict:
    any_rel = clear_rel = early_rel = hit = hit_clear = 0
    for s in range(1000, 1000 + n):
        if kind == "no_pattern":
            j = old.build("no_pattern", s)
        else:
            j = fresh.build(kind, s)
        h = {e["date"]: e["gold"] for e in j["entries"]}
        pats = find_patterns(h) if len(h) >= MIN_ENTRIES else []
        rel = [p for p in pats if relationship(p["key"])]
        target = "activity:exercise" if kind == "genuine" else None
        wrong = [p for p in rel if p["key"] != target]
        any_rel += bool(wrong)
        clear_rel += any(p["level"] == "clear" for p in wrong)
        early_rel += bool(wrong) and not any(p["level"] == "clear" for p in wrong)
        if target:
            found = [p for p in pats if p["key"] == target]
            hit += bool(found)
            hit_clear += any(p["level"] == "clear" for p in found)
    return {"kind": kind, "n": n, "wrong_any": any_rel, "wrong_clear": clear_rel, "wrong_early_only": early_rel,
            "found": hit, "found_clear": hit_clear}


def pct(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {k / n:.1%} (95% CI {lo:.1%}–{hi:.1%})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=500)
    a = ap.parse_args()
    rows = [run(k, a.n) for k in ("no_pattern", "coincidence", "too_few", "genuine")]
    md = [f"# False patterns and detection, statistics layer only ({RULES_VERSION})", "",
          f"{a.n} randomly generated journals per kind, gold labels (no model). Seeds 1000–{999 + a.n}, "
          f"none of which were used while setting the rules.", "",
          "| journal kind | claims a relationship that isn't there | …as “fairly clear” | …only as “early sign” |",
          "|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['kind']} | {pct(r['wrong_any'], r['n'])} | {pct(r['wrong_clear'], r['n'])} | "
                  f"{pct(r['wrong_early_only'], r['n'])} |")
    g = rows[-1]
    md += ["", "| genuine pattern (exercise ↔ mood) | found at all | found as “fairly clear” |", "|---|---|---|",
           f"| genuine | {pct(g['found'], g['n'])} | {pct(g['found_clear'], g['n'])} |", "",
           "*no_pattern*: sleep, mood, activities independent (midpoint generator). *coincidence*: two late nights "
           "happen to fall on low days. *too_few*: 6 entries, below the 10-entry minimum. *genuine*: mood is "
           "higher on 8 exercise days out of 21."]
    out = ROOT / "out"
    out.mkdir(exist_ok=True)
    (out / "false_positive_rate.md").write_text("\n".join(md))
    (out / "false_positive_rate.json").write_text(json.dumps(rows, indent=1))
    print("\n".join(md))


if __name__ == "__main__":
    main()
