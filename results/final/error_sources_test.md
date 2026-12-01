# Error sources, end to end

| journal | 1. extraction errors (labeled entries) | 2. patterns changed by extraction errors | 3. prose the judge rejected: model text | …code text |
|---|---|---|---|---|
| clear_pattern_s1 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 1/17 | 2/10 |
| clear_pattern_s2 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 3/15 | 1/10 |
| clear_pattern_s3 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 0/15 | 0/10 |
| missing_days_s1 | mood 0/8 wrong · sleep 0/8 wrong · bedtime 0/8 wrong | none | 1/14 | 0/3 |
| missing_days_s2 | mood 0/8 wrong · sleep 0/8 wrong · bedtime 0/8 wrong | none | 0/14 | 0/3 |
| missing_days_s3 | mood 0/8 wrong · sleep 0/8 wrong · bedtime 0/8 wrong | none | 2/15 | 0/3 |
| no_pattern_s1 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 1/16 | 0/3 |
| no_pattern_s2 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 3/15 | 0/3 |
| no_pattern_s3 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 2/16 | 0/3 |

## Details

**clear_pattern_s1**: patterns from the model’s extractions {'sleep_mood': 'clear'}, from the labels {'sleep_mood': 'clear'}
- prose: unsupported (model): every entry has a bedtime
- prose: unsupported (code): An early sign, not a firm pattern yet: 3 of your 3 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.
- prose: unsupported (code): 6 of your 6 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.

**clear_pattern_s2**: patterns from the model’s extractions {'sleep_mood': 'clear'}, from the labels {'sleep_mood': 'clear'}
- prose: overstated (model): This week, you made 7 journal entries and had an average mood score of +0.43, indicating a generally good week.
- prose: unsupported (model): This week, you made 7 entries with an average mood of +0.43, indicating a generally good week.
- prose: unsupported (model): every entry has a bedtime
- prose: overstated (code): An early sign, not a firm pattern yet: 4 of your 4 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.

**clear_pattern_s3**: patterns from the model’s extractions {'sleep_mood': 'clear'}, from the labels {'sleep_mood': 'clear'}

**missing_days_s1**: patterns from the model’s extractions {}, from the labels {}
- prose: unsupported (model): This week, you made 2 journal entries, covering 4 days.

**missing_days_s2**: patterns from the model’s extractions {}, from the labels {}

**missing_days_s3**: patterns from the model’s extractions {}, from the labels {}
- prose: unsupported (model): Overall, it was a balanced week with one notable day.
- prose: unsupported (model): This week you wrote 4 entries, with an average mood of +0.2 on a -2 to +2 scale and an average of 7.0 hours of sleep.

**no_pattern_s1**: patterns from the model’s extractions {}, from the labels {}
- prose: unsupported (model): every entry has a bedtime

**no_pattern_s2**: patterns from the model’s extractions {}, from the labels {}
- prose: unsupported (model): This week you wrote 7 entries, with an average mood of -0.4 on a -2 to +2 scale and an average of 6.3 hours of sleep.
- prose: unsupported (model): This week, you made 7 entries with an average mood score of +0.14, indicating a generally good week.
- prose: unsupported (model): This week, you made 7 entries and maintained an average mood of +1, indicating a good week overall.

**no_pattern_s3**: patterns from the model’s extractions {}, from the labels {}
- prose: unsupported (model): This week, you made 7 entries with an average mood of -0.14, indicating a neutral week overall.
- prose: overstated (model): This week, you made 7 entries with an average mood of +0.43, indicating a generally good week.
