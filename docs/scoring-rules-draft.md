# Ballon d'Or scoring rules: draft for approval

**2026-12-27 · Draft. Nothing here is approved, and no real player has been scored with it.**
The [Constitution](judging-constitution.md) and the
[approved decisions](judging-methodology.md#approved-decisions) govern. This page only proposes the
numbers they leave open. Once the owner decides, the decisions move to the methodology and this
page is removed.

## How a player would be judged

1. **Each match gets a mark.** It compares what a player did with what is normal in the role they
   played, for the time they played. Normal is 0. An ordinary good match is about +1 and an
   ordinary bad one about −1. One match can never count beyond +3 or −3.
2. **The season mark is the average**, weighted by time played. Playing more adds no merit.
3. **Small extras** are added within fixed limits.
4. **Certainty is reported separately.** It says how safely the order can be trusted.

## 1. What counts in each role

Each column adds up to 100.

| Part of the mark | Attack | Midfield | Defence | Goalkeeper |
|---|---:|---:|---:|---:|
| Goals | 45 | 20 | 5 | |
| Assists | 30 | 30 | 10 | |
| Passing | 15 | 25 | 25 | 15 |
| Defending | 10 | 25 | 60 | |
| Goalkeeping | | | | 85 |

- **One count per action.** Shots are left out because goals already contain the best of them.
  Pre-assists are left out because they overlap with assists.
- **Passing** is completed passes beyond what the same number of attempts normally gives. Many safe
  passes alone earn little.
- **Defending** is tackles and interceptions, once their meaning is confirmed.
- **Goalkeeping** is saves compared with shots faced, once both can be read.
- **Normal** is the average of everyone in that role in the stored matches, on both teams. It is
  fixed before anyone is compared. Few defenders and goalkeepers have been seen, so
  [normal stays rough for them](phase-3b.md#5-role-norms) for a long time.
- EA's rating, man of the match, wins and clean sheets earn nothing. They repeat other parts or
  describe the team.

## 2. Limits on extras

| Extra | Most it can move a season mark |
|---|---:|
| Promotion, relegation and title matches, and strong opponents. Up or down. | 0.10 |
| Covering another position well | 0.05 |
| Contribution to a promotion or title | 0.05 |
| **All extras together** | **0.15** |

A big match counts at most one and a half times. Its importance must be recorded before kickoff.
A run of four or more clearly poor matches lowers the mark a little. A single bad match does not.

In [earlier simulations](phase-3c.md#size-of-each-influence), three heroic big matches at a limit of
0.10 raised a player's chance of leading a clearly better rival from about 10% to 17%. At 0.30 it was 34%.
Cover and team success at 0.05 each let a player lead an equal rival 61% of the time, and a
better one 16%.

## 3. When standings appear

| Label | Meaning |
|---|---|
| **Separated** | The top player leads every rival with at most a 10% nominal risk that chance explains it |
| **Provisional** | The same player leads under every rule variation, but chance could still explain it |
| **No update** | A gap in the data, or another reasonable rule, could change who leads |

Monthly standings may appear as Separated or Provisional, always with the label.

**The final award.** The table below shows the choice. If it needs Separated, about two seasons in three
end without a winner even after 100 matches each. If a Provisional leader may win, there is usually a
winner, and in at least one season in five it is not truly the best player. *Proposed:* let a Provisional
leader win at the end of the cycle, with the label shown.

**How often would the order be right?** Results on 500 invented seasons each, with ten players of
different quality who play every match. Everything is readable, so real life would be worse. The
seasons contain no big matches, cover or team success, so the extras are not tested here.

| Matches each | Shown first is truly best | Shown first is truly in the top three | Separated |
|---|---:|---:|---:|
| 8 | 44% | 78% | 4% |
| 24 | 57% | 91% | 11% |
| 60 | 74% | 97% | 25% |
| 100 | 80% | 98% | 34% |

With ten equal players and 24 matches, an attacker was shown first in 27% of seasons, a midfielder in
42%, a defender in 20% and the goalkeeper in 11%. They made up 30%, 40%, 20% and 10% of the squad, so
in this test the shares favor no position. Run `uv run --frozen python scripts/scoring_draft.py` to repeat it.

## 4. The largest obstacle: defending and goalkeeping

EA's counts for tackles are unconfirmed and those for saves contradict each other. While they
cannot be read, [about 99–100% of simulated seasons](phase-3c.md#unmeasured-defending) end in No update.
Approving these rules therefore does not make standings appear.

| Option | Effect |
|---|---|
| **A. Read the end-of-match screens (proposed)** | Players save their own screen after each match. It shows tackles, possession won and passing. It also helps to separate a person's actions from those of AI teammates. More work. Whether it shows enough about goalkeepers still needs checking. |
| B. Wait for better data | No work. Standings may never appear. |
| C. Judge attack and midfield only | Quicker. It breaks Article 2, so the Constitution would have to change, and it would not be the Ballon d'Or as approved. |

## Decisions for the owner

| # | Decision | Proposed |
|---|---|---|
| 1 | Shares for each role | The table in section 1 |
| 2 | Limits on extras | The table in section 2 |
| 3 | Certainty | Provisional monthly standings are allowed. A Provisional leader may win the final award. |
| 4 | Defending and goalkeeping | Option A |
| 5 | Dates | The squad's own time zone. From the first reliable match in December 2026 to 31 August 2027. |
| 6 | Players with few matches | Listed as "Not enough evidence yet", without a rank and without a minimum number of matches. This applies while their plausible place runs from first to last. They cannot block a monthly update, but the final award is checked against them. |
| 7 | Leaving out a match | Only if announced before kickoff, for everyone in it, with a reason |
| 8 | Who checks the rules | Someone who cannot win. The squad sees the rules before they are fixed, because whoever sets them may also be a candidate. |

## After approval

1. Record the decisions in the methodology and build the rules file.
2. Test the rules on invented seasons with missing data, few matches and AI teammates.
3. Have them reviewed independently, then fix them.
4. Collect the evidence for section 4.
5. Try them once on a finished month with the names hidden.
6. The owner decides separately whether to show standings.

**What was already known.** December's matches and the squad's season totals had been seen, by the
owner and by the assistant that wrote this draft. The shares come from the roles and the approved
principles. They were not fitted to those numbers or tried on them. Disclose this with any result.
