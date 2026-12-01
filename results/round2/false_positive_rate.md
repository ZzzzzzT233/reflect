# False patterns and detection, statistics layer only (rules-v2, frozen 2026-11-30)

500 randomly generated journals per kind, gold labels (no model). Seeds 1000–1499, none of which were used while setting the rules.

| journal kind | claims a relationship that isn't there | …as “fairly clear” | …only as “early sign” |
|---|---|---|---|
| no_pattern | 14/500 = 2.8% (95% CI 1.7%–4.6%) | 1/500 = 0.2% (95% CI 0.0%–1.1%) | 13/500 = 2.6% (95% CI 1.5%–4.4%) |
| coincidence | 18/500 = 3.6% (95% CI 2.3%–5.6%) | 2/500 = 0.4% (95% CI 0.1%–1.4%) | 16/500 = 3.2% (95% CI 2.0%–5.1%) |
| too_few | 0/500 = 0.0% (95% CI 0.0%–0.8%) | 0/500 = 0.0% (95% CI 0.0%–0.8%) | 0/500 = 0.0% (95% CI 0.0%–0.8%) |
| genuine | 11/500 = 2.2% (95% CI 1.2%–3.9%) | 2/500 = 0.4% (95% CI 0.1%–1.4%) | 9/500 = 1.8% (95% CI 0.9%–3.4%) |

| genuine pattern (exercise ↔ mood) | found at all | found as “fairly clear” |
|---|---|---|
| genuine | 378/500 = 75.6% (95% CI 71.6%–79.2%) | 240/500 = 48.0% (95% CI 43.7%–52.4%) |

*no_pattern*: sleep, mood, activities independent (midpoint generator). *coincidence*: two late nights happen to fall on low days. *too_few*: 6 entries, below the 10-entry minimum. *genuine*: mood is higher on 8 exercise days out of 21.