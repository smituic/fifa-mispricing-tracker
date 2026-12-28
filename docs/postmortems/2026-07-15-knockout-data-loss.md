# Postmortem: knockout-stage price data not saved

Blameless write-up. Times are UTC unless marked.

## Summary

Kalshi's outcome labels for knockout matches carried a `Reg Time: ` prefix (`Reg Time: Spain`). The sportsbook used the plain name (`Spain`). No outcome matched, so no price rows were saved for any knockout match before the fix on July 15, 2026. No error was raised.

The same exact-name matching also dropped one outcome from 12 group matches. That was found on December 28.

## Impact

- 30 of the tournament's 104 matches have no data: every knockout match from June 28 through the semi-finals.
- 12 of the 72 group matches are missing one team's outcome: all three group games of Bosnia and Herzegovina, Congo DR, Czechia and Turkiye. A spelling difference between Kalshi and the sportsbook is the likely cause.
- The other 60 group matches, the third-place match and the final have all three outcomes.
- The lost data was not recovered. Whether it can be rebuilt from historical prices has not been checked.
- The API code at the time would have listed an affected open match as "No edge". What visitors saw is unknown.

## Timeline

| When (2026) | What happened |
| --- | --- |
| June 28 | Knockout stage begins. Last saved rows before the gap (group matches). |
| June 29 to July 14 | No World Cup rows saved on any day. |
| July 15, before the fix | Production logs show `[fifa] Saved 0 snapshot rows`. |
| July 15 | A local test run shows the problem. |
| July 15, 23:20 (6:20 PM Chicago) | Fix committed. |
| July 15, 23:21 | Production service restarted with the fix. First rows since June 28 follow. |
| July 18 and 19 | Third-place match and final captured. |
| December 28 | A database query shows the 12 partly captured group matches. |

## How it was found

A local test run for unrelated archive work printed:

```
[fifa] Saved 0 snapshot rows, 2 metadata rows
```

The metadata rows showed that both open matches had been processed, yet no prices were written. Both were priced by 7 sportsbooks and the API quota was fine.

The first theory was that Kalshi's knockout markets were two-way while the sportsbooks' were three-way. Comparing both sides for the final ruled that out: both had three outcomes, but the Kalshi labels had the prefix.

A database query then showed data for 72 matches, exactly the group stage.

## Root cause

The pricing engine looks up each Kalshi label in the sportsbook's probabilities by exact name. A label with no match is skipped without an error. The snapshot job saves only matched outcomes, so a match where every label missed saved nothing. A match where one label missed saved the other two.

## Why it wasn't detected sooner

- A skipped outcome raised no error and printed no warning.
- The log reported `Saved 0 snapshot rows`, but nothing checked it or alerted on it.
- A partly matched match still saved rows, so it looked like success.
- There were no tests, alerts or status page. `/health` only reported that the app was running.

## What fixed it

The prefix is now removed before matching ([0d9a9e2](https://github.com/smituic/fifa-mispricing-tracker/commit/0d9a9e2)).

## Action items

| Status | Action | Reference |
| --- | --- | --- |
| Done | Remove the `Reg Time: ` prefix before matching | [0d9a9e2](https://github.com/smituic/fifa-mispricing-tracker/commit/0d9a9e2) |
| Done | Log a warning when a match has odds but no outcome matches | [0d9a9e2](https://github.com/smituic/fifa-mispricing-tracker/commit/0d9a9e2) |
| Done | Add an end-to-end regression test for the prefix | [c24bfe3](https://github.com/smituic/fifa-mispricing-tracker/commit/c24bfe3) |
| Done | Send a fail alert when a match with odds saves no rows | [PR #6](https://github.com/smituic/fifa-mispricing-tracker/pull/6) |
| Open | Partial matching failures still count as healthy (12 matches affected) | |
| Open | A sport returning zero events still counts as healthy | |

The fix handles this exact prefix. A different label change would break matching again, but if no outcome matched, the alert would now report it.
