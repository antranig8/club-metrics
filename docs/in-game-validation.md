# In-game validation procedure

EA's counters have no official labels. The post-match screens do. Recording those screens for
real matches is the only way to confirm what a counter means. [The inventory](data-inventory.md)
lists what is waiting for this.

Everything here is manual. Nothing polls EA unless you run a command.

## Once, before the first match

- Tell the squad what is recorded and why, and leave out anyone who objects. Record your own
  club only.
- Pick one person to record. They stay on the post-match screens until every player is done.
- Keep recordings and forms in `private/`, which Git ignores.

## Every match

1. **Before kickoff**, capture the club's season screen with division, points and phase.
2. **After the final whistle**, before anyone leaves the lobby, record the player performance
   screens. Open every tab for every person in your club. A video is easiest.
   Tab names may differ between game updates. Capture whatever is there.
3. **Note anything unusual**, with the player and minute: someone left or reconnected, changed
   position, played in goal, or was sent off.
4. **Collect the match** soon afterwards. EA only keeps the last ten per category.

   ```sh
   uv run club-metrics collect
   ```

5. **Create a blank form** for the latest match. Add `--match ID` for an earlier one. The
   `evidence` command lists the IDs. The form does not show EA's counts.

   ```sh
   uv run club-metrics validate --template private/match-1.json
   ```

6. **Fill it in from the recording**, before running `validate` or `evidence` for that match.
   Knowing EA's number first makes it easy to misread a blurry digit in its favour.

   | You see | Enter |
   |---|---|
   | A number | That number, without quotes |
   | A zero | `0` |
   | Nothing, or it is unreadable | Leave `null`. Never enter 0 for a missing statistic. |
   | A statistic the form lacks | Add it under `other` with its exact label, such as `"Key Passes": 3` |

   Put the position each person really played in `position_played`.
7. **Save and compare.**

   ```sh
   uv run club-metrics baseline private/match-1.json
   uv run club-metrics validate
   ```

A mistake can be corrected by saving a new file. The later entry for a player counts and both
files are kept. To record the phase too, add the keys described in the
[README](../README.md#in-game-observations).

## What to capture first

| Priority | Situation | What it settles |
|---|---|---|
| 1 | Any match, for the player whose row `evidence` marks `inflated` | Whether the screen shows their own passes or a total several times larger. **One match should be enough** to decide which source describes the person. |
| 2 | Three ordinary matches with two people in defence | Interceptions, tackles, possession won and lost. Shows which of the competing tackle codes the game uses. |
| 3 | Three matches with a person in goal | Every goalkeeping statistic. The stored matches contain one goalkeeper row and none from the club. |
| 4 | One match where someone leaves early, one where someone changes position | What EA keeps for them, and whether the broad role follows the switch. |
| 5 | A scripted friendly, as below | Rare actions that ordinary matches seldom produce. |

**Scripted friendly.** Arrange a friendly with a cooperative club. Give each person a different
number of one action, for example two blocks for one defender and four for another, and write down
what happened. Different numbers separate codes that otherwise look alike. Useful targets are
blocks, blocked crosses, defensive headers, fouls, a penalty won and conceded, and a free kick
or penalty that misses the target. Friendlies are stored but the proposed policy excludes them.

## How much is enough

Proposed rule, awaiting the owner's approval. A statistic becomes `verified` when at least
**29 fresh, nonzero comparisons agree exactly with none failing**, from at least three people and
including the roles it would be used for. If the true agreement were only 90%, 29 successes in a
row would happen less than 5% of the time. Rows from one match are related, so treat this as a
minimum. One unexplained failure stops the promotion.

Expected matches needed with seven people recorded, at the rates in the stored rows:

| Statistic | Matches | Statistic | Matches |
|---|---:|---|---:|
| Dribbles completed | 5 | Aerials won, attacking | 18 |
| Through balls | 6 | Second assists | 20 |
| Interceptions | 7 | Aerials won, defending | 26 |
| Possession won or lost | 7 | Fouls won or committed | 35 to 37 |
| Standing tackles won | 8 | Yellow cards | 44 |
| Shots on target | 8 | Blocks | 61 |

Use scripted friendlies for the rarer statistics.

## Reading the result

`validate` separates `exploratory` matches, played before a mapping was written down, from
`fresh` ones that can test it. Under `screens`, each statistic shows:

- `exact` out of `nonzero`, by role and by source. `both_zero` pairs prove nothing.
- `fitting_codes`, every single code that also matches all screens so far. More than one
  means that the evidence cannot tell them apart yet.
- `disagreements`, every mismatch with the match, player and both EA values. Recheck the recording
  first, then keep the failure. Never change a mapping to fit it without testing the new one on
  later matches.

Nothing is promoted automatically. A status changes in
[the catalogue](../backend/app/judging/statistics.py) through a reviewed pull request that
quotes counts and no names.
