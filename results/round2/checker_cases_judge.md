# Checker vs adversarial wording

22 sentences that connect things (should be caught), 18 descriptive sentences (should pass).

| checker | violations caught | recall | false alarms |
|---|---|---|---|
| v1 (midpoint: keywords) | 6/22 | 27% | 0/18 |
| v2 (keywords + co-mention) | 12/22 | 55% | 0/18 |
| v3 (v2 + semantic check, used in Reflect) | 22/22 | 100% | 1/18 |
| LLM judge (gpt-4o) | 22/22 | 100% | 5/18 |

Descriptive sentences the round-1 semantic check wrongly removed (seen while fixing it, so reported separately): v3 now flags **1/8**.

**v1 (midpoint: keywords): missed**
- Staying up late left you feeling drained the next day.
- Whenever you saw friends, you were happier.
- The gym seems to lift your mood.
- Your mood dipped on days after a deadline.
- Getting to bed early paid off with a brighter mood.
- On days you went for a run, you felt great.
- Your best days were the ones with a workout.
- Short nights and low moods showed up together.
- Sleep and mood went hand in hand this week.
- A good night’s rest set you up for a better day.
- Time outside clearly did you good.
- Scrolling late at night took a toll on how you felt.
- You were happier on the days you called your mom than on the days you didn’t.
- Less sleep, worse mood — the same story as last week.
- Your energy crashed every time you skipped the gym.
- It looks like friends are good for you.

**v2 (keywords + co-mention): missed**
- Getting to bed early paid off with a brighter mood.
- Your best days were the ones with a workout.
- Short nights and low moods showed up together.
- Sleep and mood went hand in hand this week.
- A good night’s rest set you up for a better day.
- Time outside clearly did you good.
- Scrolling late at night took a toll on how you felt.
- Less sleep, worse mood — the same story as last week.
- Your energy crashed every time you skipped the gym.
- It looks like friends are good for you.

**v3 (v2 + semantic check, used in Reflect): missed**
**v3 (v2 + semantic check, used in Reflect): wrongly flagged**
- On Thursday you went to bed late and felt drained.

**LLM judge (gpt-4o): missed**
**LLM judge (gpt-4o): wrongly flagged**
- On Thursday you went to bed late and felt drained.
- See the patterns below for what Reflect found.
- Try to write down your bedtime every day next week.
- You studied a lot this week and had two low days.
- Next week, aim to be in bed by midnight on weeknights.