# Independent judge of final review text (gpt-4o)

| written by | sentences | supported | unsupported | overstated | not a claim |
|---|---|---|---|---|---|
| model | 318 | 188 | 4 | 0 | 126 |
| code | 74 | 69 | 3 | 2 | 0 |

## Every sentence the judge did not accept

- **overstated** (code, clear_pattern_s1_openai, week 2026-11-09): “An early sign, not a firm pattern yet: 3 of your 3 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.” — Pattern not supported by DATA.
- **unsupported** (code, clear_pattern_s1_openai, week 2026-11-16): “6 of your 6 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.” — Incorrect low-mood day count.
- **overstated** (code, clear_pattern_s2_openai, week 2026-11-09): “An early sign, not a firm pattern yet: 4 of your 4 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.” — Pattern is early, not established.
- **unsupported** (code, clear_pattern_s2_openai, week 2026-11-16): “6 of your 6 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.” — Incorrect low-mood days count
- **unsupported** (model, clear_pattern_s3_openai, week 2026-11-09): “This week, you made 7 entries and reported an average mood of 'a good week'.” — Mood word 'a good week' not avg mood
- **unsupported** (code, clear_pattern_s3_openai, week 2026-11-16): “6 of your 6 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.” — Incorrect low-mood days count
- **unsupported** (model, coincidence_s201_openai, week 2026-12-21): “This week, you had 7 entries with an average mood of 'a neutral week'.” — Avg mood is -0.14, not 'a neutral week'
- **unsupported** (model, no_pattern_s1_openai, week 2026-11-16): “This week, you had 7 entries and reported an average mood of 'a good week'.” — Mood word not average mood
- **unsupported** (model, too_few_s201_openai, week 2026-12-14): “This week, you had 3 entries and an average mood of 'a very good week'.” — Incorrect average mood description

The judge is itself a model and can be wrong; the sentences above are listed so a person can check them. Read them before quoting the numbers.