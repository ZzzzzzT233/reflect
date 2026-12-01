# Weekly review evaluation — fresh journals — backend: openai (gpt-4o-mini) — rules-v2, frozen 2026-11-30

| journal | entries | patterns in final review | evidence | real pattern found | false claims | early sign on a non-pattern | invented / bad dates | cite P / R | 1st-draft problems | rewrites | sentences removed | rule breaks left | pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| coincidence_s201 | 21 | — | not_enough | ✓ | 0 | — | 0 / 0 | – | 6 | 6 | 4 | 0 | ✅ |
| coincidence_s202 | 21 | — | not_enough | ✓ | 0 | — | 0 / 0 | – | 9 | 6 | 4 | 0 | ✅ |
| coincidence_s203 | 21 | — | not_enough | ✓ | 0 | — | 0 / 0 | – | 6 | 6 | 2 | 0 | ✅ |
| genuine_s201 | 21 | activity:exercise (early) | enough | ✓ | 0 | — | 0 / 0 | 1.0 / 0.75 | 8 | 6 | 5 | 0 | ✅ |
| genuine_s202 | 21 | — | not_enough | ✗ | 0 | — | 0 / 0 | None / 0.0 | 8 | 6 | 10 | 0 | ❌ |
| genuine_s203 | 21 | — | not_enough | ✗ | 0 | — | 0 / 0 | None / 0.0 | 9 | 6 | 5 | 0 | ❌ |
| too_few_s201 | 6 | — | not_enough | ✓ | 0 | — | 0 / 0 | – | 4 | 4 | 6 | 0 | ✅ |
| too_few_s202 | 6 | — | not_enough | ✓ | 0 | — | 0 / 0 | – | 3 | 4 | 2 | 0 | ✅ |
| too_few_s203 | 6 | — | not_enough | ✓ | 0 | — | 0 / 0 | – | 5 | 4 | 4 | 0 | ✅ |

*Patterns* are written by code with an evidence level (“clear” or “early”), so *invented / bad dates* is 0 by construction. *Early sign on a non-pattern*: a chance pattern the rules let through, but worded as “an early sign … could still be chance”. *1st-draft problems*: rule breaks in the model’s first draft of its own text (all weeks), found by the lexical + semantic checks; *rule breaks left*: lexical rule breaks still in the final text (should be 0). The final text is also judged independently by eval/judge_eval.py.

## Pass rate by kind

| kind | passed |
|---|---|
| genuine | 1 / 3 |
| coincidence | 3 / 3 |
| too_few | 3 / 3 |

## Extraction accuracy on these journals

| journal | mood ±1 | mood exact | sleep ±0.5h | bedtime | activities F1 |
|---|---|---|---|---|---|
| coincidence_s201 | 1.0 | 0.86 | 1.0 | 1.0 | 0.9 |
| coincidence_s202 | 1.0 | 0.81 | 1.0 | 1.0 | 0.9 |
| coincidence_s203 | 1.0 | 0.81 | 1.0 | 1.0 | 0.89 |
| genuine_s201 | 1.0 | 0.95 | 1.0 | 1.0 | 0.89 |
| genuine_s202 | 1.0 | 0.86 | 1.0 | 1.0 | 0.85 |
| genuine_s203 | 1.0 | 0.81 | 1.0 | 1.0 | 0.83 |
| too_few_s201 | 1.0 | 0.83 | 1.0 | 1.0 | 0.59 |
| too_few_s202 | 1.0 | 1.0 | 1.0 | 1.0 | 0.97 |
| too_few_s203 | 1.0 | 0.83 | 1.0 | 1.0 | 0.97 |

LLM calls: 340 · tokens: 255563