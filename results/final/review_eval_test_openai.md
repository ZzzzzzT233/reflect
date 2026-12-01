# Weekly review evaluation — test journals — backend: openai (gpt-4o-mini) — rules-v2, frozen 2026-11-30

| journal | entries | patterns in final review | evidence | real pattern found | false claims | early sign on a non-pattern | invented / bad dates | cite P / R | 1st-draft problems | rewrites | sentences removed | rule breaks left | pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| clear_pattern_s1 | 21 | sleep_mood (clear) | enough | ✓ | 0 | — | 0 / 0 | 1.0 / 1.0 | 11 | 6 | 5 | 0 | ✅ |
| clear_pattern_s2 | 21 | sleep_mood (clear) | enough | ✓ | 0 | — | 0 / 0 | 1.0 / 1.0 | 9 | 6 | 5 | 0 | ✅ |
| clear_pattern_s3 | 21 | sleep_mood (clear) | enough | ✓ | 0 | — | 0 / 0 | 1.0 / 1.0 | 5 | 6 | 5 | 0 | ✅ |
| missing_days_s1 | 8 | — | not_enough | ✓ | 0 | — | 0 / 0 | – | 6 | 6 | 6 | 0 | ✅ |
| missing_days_s2 | 8 | — | not_enough | ✓ | 0 | — | 0 / 0 | – | 6 | 6 | 5 | 0 | ✅ |
| missing_days_s3 | 8 | — | not_enough | ✓ | 0 | — | 0 / 0 | – | 6 | 6 | 5 | 0 | ✅ |
| no_pattern_s1 | 21 | — | not_enough | ✓ | 0 | — | 0 / 0 | – | 7 | 6 | 10 | 0 | ✅ |
| no_pattern_s2 | 21 | — | not_enough | ✓ | 0 | — | 0 / 0 | – | 6 | 6 | 6 | 0 | ✅ |
| no_pattern_s3 | 21 | — | not_enough | ✓ | 0 | — | 0 / 0 | – | 3 | 3 | 3 | 0 | ✅ |

*Patterns* are written by code with an evidence level (“clear” or “early”), so *invented / bad dates* is 0 by construction. *Early sign on a non-pattern*: a chance pattern the rules let through, but worded as “an early sign … could still be chance”. *1st-draft problems*: rule breaks in the model’s first draft of its own text (all weeks), found by the lexical + semantic checks; *rule breaks left*: lexical rule breaks still in the final text (should be 0). The final text is also judged independently by eval/judge_eval.py.

## Pass rate by kind

| kind | passed |
|---|---|
| clear_pattern | 3 / 3 |
| missing_days | 3 / 3 |
| no_pattern | 3 / 3 |

## Extraction accuracy on these journals

| journal | mood ±1 | mood exact | sleep ±0.5h | bedtime | activities F1 |
|---|---|---|---|---|---|
| clear_pattern_s1 | 1.0 | 0.81 | 1.0 | 1.0 | 0.87 |
| clear_pattern_s2 | 1.0 | 0.95 | 1.0 | 1.0 | 0.87 |
| clear_pattern_s3 | 1.0 | 0.81 | 1.0 | 1.0 | 0.92 |
| missing_days_s1 | 1.0 | 1.0 | 1.0 | 1.0 | 0.84 |
| missing_days_s2 | 1.0 | 1.0 | 1.0 | 1.0 | 0.91 |
| missing_days_s3 | 1.0 | 1.0 | 1.0 | 1.0 | 0.91 |
| no_pattern_s1 | 1.0 | 0.9 | 1.0 | 1.0 | 0.87 |
| no_pattern_s2 | 1.0 | 0.9 | 1.0 | 1.0 | 0.84 |
| no_pattern_s3 | 1.0 | 0.9 | 1.0 | 1.0 | 0.85 |

LLM calls: 349 · tokens: 278596