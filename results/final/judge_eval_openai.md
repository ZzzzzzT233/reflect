# Independent judge of final review text (gpt-4o)

| written by | sentences | supported | unsupported | overstated | not a claim |
|---|---|---|---|---|---|
| model | 252 | 121 | 19 | 3 | 109 |
| code | 74 | 71 | 2 | 1 | 0 |

## Every sentence the judge did not accept

- **unsupported** (model, clear_pattern_s1_openai, week 2026-11-09): “every entry has a bedtime” — Not all entries have bedtime.
- **unsupported** (code, clear_pattern_s1_openai, week 2026-11-09): “An early sign, not a firm pattern yet: 3 of your 3 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.” — Only 2 low-mood days after late night.
- **unsupported** (code, clear_pattern_s1_openai, week 2026-11-16): “6 of your 6 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.” — Incorrect number of low-mood days
- **overstated** (model, clear_pattern_s2_openai, week 2026-11-02): “This week, you made 7 journal entries and had an average mood score of +0.43, indicating a generally good week.” — 0.43 is not generally good
- **overstated** (code, clear_pattern_s2_openai, week 2026-11-09): “An early sign, not a firm pattern yet: 4 of your 4 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.” — States 4 low-mood days, data shows 3.
- **unsupported** (model, clear_pattern_s2_openai, week 2026-11-16): “This week, you made 7 entries with an average mood of +0.43, indicating a generally good week.” — 0.43 is not generally good
- **unsupported** (model, clear_pattern_s2_openai, week 2026-11-16): “every entry has a bedtime” — not all entries have bedtime
- **unsupported** (model, coincidence_s203_openai, week 2026-12-07): “There was one late night on December 11th.” — Late night was on December 13th
- **unsupported** (model, coincidence_s203_openai, week 2026-12-14): “Last week, you aimed to keep journaling daily, but you didn't make entries on 6 days.” — Data shows 7 entries this week
- **unsupported** (model, genuine_s201_openai, week 2026-12-07): “This week you wrote 7 entries, with an average mood of +0.9 on a -2 to +2 scale and an average of 7.6 hours of sleep.” — Average mood is 0.86, not 0.9
- **unsupported** (model, genuine_s201_openai, week 2026-12-14): “This week, you made 7 entries and had an average mood of +1, indicating a good week.” — avg_mood 1 not 'good'
- **unsupported** (model, genuine_s202_openai, week 2026-12-14): “every entry has a bedtime” — 2026-12-20 missing bedtime
- **unsupported** (model, genuine_s202_openai, week 2026-12-21): “every entry has a bedtime” — Contradicts self-report summary
- **overstated** (model, genuine_s203_openai, week 2026-12-14): “Last week, you aimed to keep journaling daily, and you made entries on 7 days, which is great!” — No evidence of last week's aim
- **unsupported** (model, missing_days_s1_openai, week 2026-11-02): “This week, you made 2 journal entries, covering 4 days.” — Entries cover 2 days, not 4
- **unsupported** (model, missing_days_s3_openai, week 2026-11-02): “Overall, it was a balanced week with one notable day.” — DATA shows no notable day.
- **unsupported** (model, missing_days_s3_openai, week 2026-11-09): “This week you wrote 4 entries, with an average mood of +0.2 on a -2 to +2 scale and an average of 7.0 hours of sleep.” — Incorrect average mood value.
- **unsupported** (model, no_pattern_s1_openai, week 2026-11-09): “every entry has a bedtime” — Not all entries have bedtime.
- **unsupported** (model, no_pattern_s2_openai, week 2026-11-02): “This week you wrote 7 entries, with an average mood of -0.4 on a -2 to +2 scale and an average of 6.3 hours of sleep.” — Average mood is -0.43, not -0.4
- **unsupported** (model, no_pattern_s2_openai, week 2026-11-09): “This week, you made 7 entries with an average mood score of +0.14, indicating a generally good week.” — 0.14 is not generally good
- **unsupported** (model, no_pattern_s2_openai, week 2026-11-16): “This week, you made 7 entries and maintained an average mood of +1, indicating a good week overall.” — avg_mood 1 not 'good' week
- **unsupported** (model, no_pattern_s3_openai, week 2026-11-09): “This week, you made 7 entries with an average mood of -0.14, indicating a neutral week overall.” — Average mood -0.14 is not neutral
- **overstated** (model, no_pattern_s3_openai, week 2026-11-16): “This week, you made 7 entries with an average mood of +0.43, indicating a generally good week.” — 0.43 is not generally good
- **unsupported** (model, too_few_s201_openai, week 2026-12-14): “This week, you made 3 entries and had an average mood of +2, indicating a very good week.” — avg mood 2 not 'very good'
- **unsupported** (model, too_few_s202_openai, week 2026-12-14): “This week, you made 3 entries with an average mood of +1.33, indicating a good week overall.” — avg_mood 1.33 is not 'good'

The judge is itself a model and can be wrong; the sentences above are listed so a person can check them. Read them before quoting the numbers.