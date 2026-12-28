# Postmortem: stored kickoff times were hours late

Blameless write-up. Dates are Chicago time. Times ending in Z are UTC.

## Summary

The archive shows each finished match's last prices saved before kickoff. A backfill script stored Kalshi's `occurrence_datetime` as the kickoff time, which was hours late. In-game prices passed the cutoff and appeared as large edges.

## Impact

- **World Cup:** the public archive used the wrong times from July 28 to November 3 (98 days). The top edge shown was 37%. After the fix it was 2.25%.
- **MLB:** caught in a preview, before MLB was switched to archive. 15 edges over 10% became 1 after the fix.
- A backfill re-run on November 3 also replaced correct MLB kickoff times with wrong ones for about 450 games.
- Saved price rows were not changed. The fault was in the kickoff field used to choose among them.
- How many World Cup matches showed wrong values, and whether any visitor relied on them, is unknown.

## Timeline

| When (2026) | What happened |
| --- | --- |
| July 28 | Kickoff time added to the backfill ([85eb8d3](https://github.com/smituic/fifa-mispricing-tracker/commit/85eb8d3)). It is run on the server and fills 74 World Cup matches. |
| July 28 | A 37% edge on Switzerland vs Bosnia and Herzegovina is investigated and judged real. The World Cup is switched to archive. |
| November 3 | The MLB backfill is re-run. An archive preview shows edges of 30.7%, 24% and 17%. |
| November 3 | The top five MLB prices turn out to be from 2.5 to 3 hours after first pitch. Stored kickoffs are exactly 3 hours later than the ticker times. |
| November 3 | Live NFL markets confirm that `occurrence_datetime` is kickoff plus 3 hours. |
| November 3 | Stored times are corrected and the code fix is committed ([b9302ba](https://github.com/smituic/fifa-mispricing-tracker/commit/b9302ba)). |

## Root cause

- `occurrence_datetime` was assumed to be the kickoff time. For scheduled markets it is kickoff plus 3 hours. For settled markets it is the result time, about 2 hours after kickoff.
- The backfill let a new value overwrite a stored one, so a re-run could replace an exact time with a wrong one.

Of the 74 World Cup values, 19 were scheduled times, 46 were result times and 9 were empty.

## Why it wasn't detected sooner

- The July 28 check compared the price's timestamp (20:33Z) with the stored kickoff (22:00Z). The stored value was itself wrong: the real kickoff was 19:00Z, so the price was from about 93 minutes into the match.
- That match had only two of three outcomes, with edges of +37% and -47%. In a fully matched market the edges should sum to roughly zero. This was missed.
- No test covered how kickoff times were derived.

MLB exposed the problem because its tickers include the start time, which gave a second source to compare against.

## What fixed it

**Code** ([b9302ba](https://github.com/smituic/fifa-mispricing-tracker/commit/b9302ba)): use the ticker's start time when it has one, otherwise `occurrence_datetime` minus 3 hours. Never overwrite a stored kickoff.

**Data:** because the new code does not overwrite, a one-off script (not in the repo) corrected the database after a backup:

- MLB: all 1,282 kickoffs recalculated from the ticker times.
- World Cup: 3 hours subtracted from every stored value, with a guard against running twice. For result times this puts the cutoff about an hour early, which excludes in-game prices.
- The 9 empty values were set to midnight Eastern on the match date.

The first attempt failed on fractional seconds and was rolled back. The second succeeded.

## Action items

| Status | Action | Reference |
| --- | --- | --- |
| Done | Derive kickoff from the ticker, or subtract 3 hours | [b9302ba](https://github.com/smituic/fifa-mispricing-tracker/commit/b9302ba) |
| Done | Never overwrite a stored kickoff | [b9302ba](https://github.com/smituic/fifa-mispricing-tracker/commit/b9302ba) |
| Done | Correct the stored World Cup and MLB times | One-off script, November 3 |
| Open | Test the kickoff calculation and the no-overwrite rule | |
| Open | Test that the archive only picks prices from before kickoff | |
| Open | A match with no stored kickoff still uses its last price, which may be in-game | |
| Open | Flag a match whose edges do not sum to roughly zero | |
