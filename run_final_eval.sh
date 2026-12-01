#!/usr/bin/env bash
# Final evaluation, everything in one go (needs OPENAI_API_KEY in .env; about 15-25 minutes, well under $1).
# Results are copied to results/<name>/ (default: final), e.g. ./run_final_eval.sh round2. Your journal is never modified.
set -e
cd "$(dirname "$0")"
python3 -m pip install -q -r requirements.txt

echo "== 1/8 offline tests (scrub, deletion, importer, wording)"
python3 tests/test_core.py

echo "== 2/8 false patterns at scale, frozen rules (no model)"
python3 eval/false_positive_rate.py

echo "== 3/8 checker vs adversarial wording (+ semantic check + independent judge)"
python3 eval/checker_cases.py --judge

echo "== 4/8 demo journal: extraction + goal follow-up"
python3 -m reflect.cli demo

echo "== 5/8 weekly reviews: midpoint journals and fresh journals"
python3 data/make_test_journals.py > /dev/null
python3 data/make_fresh_journals.py > /dev/null
python3 eval/review_eval.py --set test
python3 eval/review_eval.py --set fresh

echo "== 6/8 independent judge of every review written in step 5"
python3 eval/judge_eval.py out/*_s[0-9]*_openai.sqlite

echo "== 7/8 error sources"
python3 eval/error_sources.py --set fresh
python3 eval/error_sources.py --set test

echo "== 8/8 your own journal (only if you labeled entries in the app's Label tab)"
LABELS=$(python3 -c "import sqlite3,os; print(sqlite3.connect('reflect.sqlite').execute('select count(*) from labels').fetchone()[0] if os.path.exists('reflect.sqlite') else 0)" 2>/dev/null || echo 0)
if [ "$LABELS" -gt 0 ]; then
  python3 eval/own_journal_eval.py
  python3 eval/judge_eval.py out/own_eval.sqlite
  python3 eval/error_sources.py --own
else
  echo "   no labels yet, skipped"
fi

NAME=${1:-final}
mkdir -p results/$NAME
cp out/false_positive_rate.md out/checker_cases_judge.md out/demo_report_openai.md \
   out/review_eval_test_openai.md out/review_eval_fresh_openai.md out/reading_sheet_fresh_openai.md \
   out/judge_eval_openai.md out/error_sources_fresh.md out/error_sources_test.md results/$NAME/ 2>/dev/null || true
# your own journal's reviews contain your entries' content: they stay in out/ and are NOT copied.
# Only the error-source summary (numbers + short examples) is copied; read it before committing.
cp out/error_sources_own.md results/$NAME/ 2>/dev/null || true
echo; echo "Done. Summaries are in results/$NAME/. Read results/$NAME/error_sources_own.md before committing it."
