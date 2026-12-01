# Error sources, end to end

| journal | 1. extraction errors (labeled entries) | 2. patterns changed by extraction errors | 3. prose the judge rejected: model text | …code text |
|---|---|---|---|---|
| clear_pattern_s1 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 0/19 | 2/10 |
| clear_pattern_s2 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 0/19 | 2/10 |
| clear_pattern_s3 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 1/20 | 1/10 |
| missing_days_s1 | mood 0/8 wrong · sleep 0/8 wrong · bedtime 0/8 wrong | none | 0/19 | 0/3 |
| missing_days_s2 | mood 0/8 wrong · sleep 0/8 wrong · bedtime 0/8 wrong | none | 0/18 | 0/3 |
| missing_days_s3 | mood 0/8 wrong · sleep 0/8 wrong · bedtime 0/8 wrong | none | 0/18 | 0/3 |
| no_pattern_s1 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 1/18 | 0/3 |
| no_pattern_s2 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 0/17 | 0/3 |
| no_pattern_s3 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 0/20 | 0/3 |

## Details

**clear_pattern_s1**: patterns from the model’s extractions {'sleep_mood': 'clear'}, from the labels {'sleep_mood': 'clear'}
- prose: overstated (code): An early sign, not a firm pattern yet: 3 of your 3 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.
- prose: unsupported (code): 6 of your 6 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.

**clear_pattern_s2**: patterns from the model’s extractions {'sleep_mood': 'clear'}, from the labels {'sleep_mood': 'clear'}
- prose: overstated (code): An early sign, not a firm pattern yet: 4 of your 4 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.
- prose: unsupported (code): 6 of your 6 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.

**clear_pattern_s3**: patterns from the model’s extractions {'sleep_mood': 'clear'}, from the labels {'sleep_mood': 'clear'}
- prose: unsupported (model): This week, you made 7 entries and reported an average mood of 'a good week'.
- prose: unsupported (code): 6 of your 6 low-mood days came after a late night (bed after 1am or under 6 hours of sleep), compared with 0% of your other days.

**missing_days_s1**: patterns from the model’s extractions {}, from the labels {}

**missing_days_s2**: patterns from the model’s extractions {}, from the labels {}

**missing_days_s3**: patterns from the model’s extractions {}, from the labels {}

**no_pattern_s1**: patterns from the model’s extractions {}, from the labels {}
- prose: unsupported (model): This week, you had 7 entries and reported an average mood of 'a good week'.

**no_pattern_s2**: patterns from the model’s extractions {}, from the labels {}

**no_pattern_s3**: patterns from the model’s extractions {}, from the labels {}
