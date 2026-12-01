# Error sources, end to end

| journal | 1. extraction errors (labeled entries) | 2. patterns changed by extraction errors | 3. prose the judge rejected: model text | …code text |
|---|---|---|---|---|
| coincidence_s201 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 0/15 | 0/3 |
| coincidence_s202 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 0/15 | 0/3 |
| coincidence_s203 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 2/17 | 0/3 |
| genuine_s201 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 2/14 | 0/5 |
| genuine_s202 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 2/13 | 0/3 |
| genuine_s203 | mood 0/21 wrong · sleep 0/21 wrong · bedtime 0/21 wrong | none | 1/15 | 0/3 |
| too_few_s201 | mood 0/6 wrong · sleep 0/6 wrong · bedtime 0/6 wrong | none | 1/8 | 0/2 |
| too_few_s202 | mood 0/6 wrong · sleep 0/6 wrong · bedtime 0/6 wrong | none | 1/9 | 0/2 |
| too_few_s203 | mood 0/6 wrong · sleep 0/6 wrong · bedtime 0/6 wrong | none | 0/9 | 0/2 |

## Details

**coincidence_s201**: patterns from the model’s extractions {}, from the labels {}

**coincidence_s202**: patterns from the model’s extractions {}, from the labels {}

**coincidence_s203**: patterns from the model’s extractions {}, from the labels {}
- prose: unsupported (model): There was one late night on December 11th.
- prose: unsupported (model): Last week, you aimed to keep journaling daily, but you didn't make entries on 6 days.

**genuine_s201**: patterns from the model’s extractions {'activity:exercise': 'early'}, from the labels {'activity:exercise': 'early'}
- prose: unsupported (model): This week you wrote 7 entries, with an average mood of +0.9 on a -2 to +2 scale and an average of 7.6 hours of sleep.
- prose: unsupported (model): This week, you made 7 entries and had an average mood of +1, indicating a good week.

**genuine_s202**: patterns from the model’s extractions {}, from the labels {}
- prose: unsupported (model): every entry has a bedtime
- prose: unsupported (model): every entry has a bedtime

**genuine_s203**: patterns from the model’s extractions {}, from the labels {}
- prose: overstated (model): Last week, you aimed to keep journaling daily, and you made entries on 7 days, which is great!

**too_few_s201**: patterns from the model’s extractions {}, from the labels {}
- prose: unsupported (model): This week, you made 3 entries and had an average mood of +2, indicating a very good week.

**too_few_s202**: patterns from the model’s extractions {}, from the labels {}
- prose: unsupported (model): This week, you made 3 entries with an average mood of +1.33, indicating a good week overall.

**too_few_s203**: patterns from the model’s extractions {}, from the labels {}
