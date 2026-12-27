# Phase 3A: judging methodology proposal

**2026-12-27 · Proposal. Nothing here is approved, active or implemented.** The
[Constitution](judging-constitution.md) governs. It contains no weights, thresholds or
rankings. Awards stay blocked by the [Phase 2B limits](phase-2b.md#attribution).

**In short.** Compare each appearance with what is normal for the role played. Average over
the matches a player actually played. State how firmly the evidence separates the leader.
Let secondary evidence decide only between close candidates. Ballon d'Or and Player of the
Month use the same method on different windows.

## The question an award answers

*How well did this player perform, for the role they were playing, in the matches they
played in this window?* This describes what happened. It does not estimate who is the better
player, and it does not count how often anyone turned up.

## Method

| Step | Rule | Main safeguard |
|---|---|---|
| 1. Admit | Apply the approved [evidence policy](phase-2.md#decisions-for-approval). Each field of each appearance is a number, disputed, unknown or not applicable. Only approved statistics enter. | Unknown is never zero. A keeper who faced no shots has no shot-stopping result for that match. |
| 2. Credit once | Use one credit per action. Split overlapping counts into separate parts, such as goals and shots that did not score. | EA rating, man of the match, clean sheets, goals conceded and results stay out of merit. They repeat goals or describe the team. |
| 3. Compare with the role | Take the difference from the norm for the role played in that match and the minutes played, in units of that role's normal spread. Cap each difference. | Norms come from people outside the club and are fixed before the window opens. |
| 4. Combine | Average a universal part, with the same questions for everyone (keeping the ball, creating, winning it back, discipline), and a position-specific part. | Scale the result so that no role varies more by construction. A missing part is not filled in or redistributed. |
| 5. Average | Take the mean over appearances, weighted by share of the match played and by importance known before kickoff. | Volume adds confidence, never merit. |
| 6. Test | Resample whole matches and norms to see which candidates are comparable. Then repeat with each source of disputed fields, the approved weight ranges, partial pooling and a comparison with teammates in the same match. | One result never hides the others. |
| 7. Decide | **Clear leader** if nobody is comparable and the repeats agree. **Leader among comparable candidates** if the repeats agree but others are close. **Unresolved** if the repeats name different leaders. Secondary evidence adds a small capped amount within the comparable group only. | Too little evidence means "not evaluated", never last place. |
| 8. Explain | Report the contributions, tests, exclusions and the fingerprints of inputs, policy, catalogue and norms. | The same inputs reproduce the same report. |

**Consistency** is the capped average itself. Also show the share of matches above the role
norm and the result per month. Neither adds points. **Decisive matches** count more whether
they went well or badly, and only if the phase was recorded before kickoff. They are credited
here and nowhere else. **Collective achievements** and **adaptability** are secondary evidence.
Scale an achievement by the player's average in the matches that earned it, not by how many they
played. That average is already part of merit, so the cap must stay small. Absence of an
achievement is "not applicable", never a deduction. Adaptability means holding a
level in more than one role, not the number of roles tried.

**Opposition strength** is not used. The only ratings available were read after the match.
A future adjustment should change what is expected of a player, within a cap. It should not
add merit for a hard fixture.

| | Player of the Month | Ballon d'Or |
|---|---|---|
| Window | Calendar month, UTC | Fixed season dates, UTC, announced in advance |
| Method, norms, weight ranges | Same version | Same version |
| Minimum evidence | Set separately | Set separately |
| Typical outcome | Leader among several comparable players | Clear leader more often, not guaranteed |
| Relation | None | Recalculated from appearances. Monthly awards and scores never feed into it, because a two-match month would count as much as a twenty-match month. |

## What the scenarios showed

[The script](../scripts/methodology_scenarios.py) uses synthetic players only. Run it with
`uv run --frozen python scripts/methodology_scenarios.py`. Unless stated, there are ten
candidates and 30 matches, and one appearance has a reliability of 0.2, meaning one fifth of its
variance reflects lasting differences between players.

That matches EA's rating in the 68 stored club rows from ten people, using one-way variance
components after removing outfield role means and spreads. Six counts ranged from 0 to 0.6.
**Disputed rows can pass for skill.** Without them passing fell from 0.62 to 0.05, tackles from
0.37 to 0.13 and the rating to 0.15. One person's data left entirely. These figures are
exploratory and imprecise, and 0.2 may be optimistic.

| Question | Result | Consequence |
|---|---|---|
| Can attendance decide it? | Half the field played 10 matches and half 40. The 10-match half should win 50%. It won 0% on totals, 56% on plain averages, 44% on pooled averages and 34% on a cautious lower bound. | Use the plain average. Pooling and lower bounds quietly reward attendance. Report when pooling names someone else. |
| How much evidence is enough? | Against 40 matches, the plain-average advantage of a small sample was 62% at 5, 56% at 10, 53% at 15 and 51% at 20. | A minimum limits luck. Ten is a tolerance choice, not a statistical fact. |
| What can a month show? | With 8 matches each, the truly best player led 54% of the time and a clear leader emerged in 8%. With 30, 72% and 31%. At a reliability of 0.1 these fall to 41% and 1%, then 61% and 16%. | Expect comparable groups. Say so with every award. |
| Can every position win? | On raw totals, a truly best defender won 11% and keeper 6%. With role norms but only today's cross-checked fields, awards were spread fairly, yet the best defender won 29% and keeper 20%. With evidence for every role, all won 71–72%. | Equal representation can hide a lottery. Judge fairness by whether the best player in each role can win. |
| Can the club be its own norm? | A lone keeper never won, because they are compared with themselves. | Use outside norms. With 10 reference people per role, forwards' share of awards still moved by ±14 points, and ±8 with 30. |
| Can a role label be exploited? | An average forward listed as a defender always won on today's fields, and still won 47% with capped differences. With defending measured, never. | Do not judge a role before its own work is measured. Check labels against observed roles. |
| How should disputed fields count? | With 12 of 20 matches disputed, dropping them removed the candidate. The higher source won 30% instead of 10% if wrong, the lower source 2%. Leaving only the disputed field unknown gave 10–11%. | Keep the appearance, leave the field unknown, then check both sources. Requiring agreement left 10–22% unresolved. |
| Does double counting matter? | Counting shooting three ways raised the best shooter's wins from 32% to 57% and cut the truly best player's from 72% to 54%. | One credit per action. |
| How should peaks count? | Rare huge games beat steady quality in 20% of plain averages and 0% of capped ones. Subtracting variance ranked an average player above a better but streaky one 62% of the time. | Cap each match. Do not penalize variance. |
| How should decisive matches count? | Extra weight left equal players at 50%. A bonus per good decisive match gave 72% to whoever played them. Labelling matches decisive only after winning them gave 68%. Three heroic matches overtook a much better season 23% of the time at weight 2 and 53% at weight 3. | Small symmetric weight, recorded in advance. |
| Who covers another role? | A player covering a second role for a third of matches won 5% against an equal when judged by their usual role, 35% when judged by the role played, and 65% with a bonus per role. | Judge by the role played. The remaining cost of unfamiliarity must be measured. |
| Can players pick easy matches? | Playing only the easier half gave 77% when difficulty varied widely and 44% when mildly, against 22% for missing matches at random. Comparing with teammates in the same match restored 22%. | Run that comparison as a test. Make it the main result if match difficulty proves material. |
| How strong can secondary evidence be? | Up to half a standard deviation changed the winner in 13–15% of cases at little cost in merit. Choosing freely within the comparable group changed 69% at 8 matches. | Cap it. The group limit alone is not enough. |
| How much do weights matter? | Other plausible weights kept the winner about 80% of the time. Replaying the matches kept it 40% at 8 and 67% at 40. | Approve ranges. Better evidence matters more than exact weights. |

"Truly best" means the highest underlying level in the simulation. An award for performances
given can rightly go to someone else, which is why every result states its confidence.
The scenarios assume mostly normal, independent performances, equal spread of merit in every role,
disputes unrelated to performance and known reliability. Real results will be less certain.
They compare methods. They do not calibrate them.

## Alternatives considered

| Approach | Strength | Weakness | Proposed use |
|---|---|---|---|
| Role-adjusted EA rating | Covers every role today | Unpublished formula, repeats goals, [lower on disputed rows](phase-2b.md#attribution) | Comparison only |
| Points per action | Easy to explain | Favors volume and attacking roles | None |
| Percentile within role | Robust, readable | Hides how exceptional a performance was. Coarse with few people. | Display |
| Capped difference from role norm | Fair across roles if norms are good | Needs outside norms | Main result |
| Full hierarchical model | Handles all uncertainty together | Depends on priors with ten candidates. Hard to explain. | Test in step 6 |
| Impact on goal difference | Could capture unrecorded defending | Few matches, shared line-ups, AI teammates, relies on team results | None for now |
| Weights learned from winning | Looks objective | Rewards team success, against Article 4 | None |
| Peer vote | Sees what data misses | Popularity and attendance bias | Optional for unresolved cases |

Published work supports the caution. [League tables](https://www.bristol.ac.uk/media-library/sites/cmm/migrated/documents/statistical-issues-for-league-tables1.pdf)
need visible uncertainty. [No single estimate](https://rss.onlinelibrary.wiley.com/doi/abs/10.1111/1467-9868.00135)
is best for values, spread and ranks at once. [Weight ranges](https://www.sciencedirect.com/science/article/abs/pii/S037722179700163X)
can replace exact weights by reporting how many of them each candidate wins under.

## Decisions for approval

These are value judgements. Data cannot settle them. The [Phase 2 decisions](phase-2.md#decisions-for-approval)
on dates, categories, forfeits, playing time and data sharing also remain open.

| # | Decision | Recommendation |
|---|---|---|
| 1 | What an award recognizes | Performance in the matches played, not estimated ability. This makes the plain average the main result. |
| 2 | Equal footing between roles | Being equally far above the norm counts the same in every role. |
| 3 | Universal and position-specific parts | Agree ranges for their balance and contents before anyone sees results, without names attached. |
| 4 | Decisive matches | Small symmetric weight inside merit, no separate bonus. The owner records the phase before kickoff. Unknown phases count normally. |
| 5 | Secondary evidence | Collective achievements and adaptability only, capped, within the comparable group. |
| 6 | No clear leader | Name the leader and state who is comparable. If the result is unresolved, share the award between the names the repeats produce. |
| 7 | Minimum evidence | Choose an acceptable small-sample advantage, then derive the minimum for each window. Account for noisier roles, since twice the noise needs four times the matches. This replaces the proposed ten. |
| 8 | Roles without adequate evidence | Hold official awards while any candidate's role cannot be judged. Do not exclude those players or judge them on passing alone. |
| 9 | Source of role norms | Decide whether research may collect other public clubs. The ten stored matches gave about 2 opposing forwards, 2 midfielders, 0.5 defenders and 0.1 keepers per match. Thirty people per role would take about 60 matches for defenders and 300 for keepers. Opponents are usually seen once, so matching the scenario's precision needs three to four times as many. |
| 10 | Early exits and unresolved matches | No penalty. Show the count. Check whether the leader would still lead had their own unresolved matches gone poorly, and say so if not. Leaving a bad match then gains little, and nobody else's exits can block an award. |
| 11 | Freezing the rules | Fix the method and share it with the group before a window opens. Changes apply to the next one. Those choosing weights may also be candidates. |

## Validation required

These are factual questions. Approval cannot replace the evidence. Pass criteria need
agreement before the data is examined.

| # | Question | Evidence needed | Blocks |
|---|---|---|---|
| A | Do recorded actions belong to the player? | [Controlled sessions](in-game-validation.md#what-to-test) with logged control, short and full rosters | Everything |
| B | Which statistics measure defending and goalkeeping? | Paired screens for tackles, interceptions, blocks, saves and shots faced. None is currently usable. | Any award with a defender or keeper |
| C | Are role labels right? Is one midfield role enough? | Observed positions against EA's role. Holding and attacking midfielders share one label. | Step 3 |
| D | What is normal in each role? | Outside players, counted by person. Opponents seen only against this club reflect its strengths, so compare with another source. | Step 3 |
| E | How reliable is one appearance, by statistic and role? | Repeated appearances, resampled by match | Steps 5 to 7, decision 7 |
| F | Do different credits share the same action? | An assist is normally also a completed pass, yet the catalogue lists them in separate families. | Step 2 |
| G | Does difficulty vary by match? | Match-level variation. Opponent ratings are only seen afterwards, so a pre-match source must be found first. | Teammate comparison, opposition strength |
| H | What does an unfamiliar role cost? | Players observed in several roles, with preferred roles stated in advance | Adaptability |
| I | Who loses evidence? | Disputes, exits and exclusions by role, person and playing time. Two IDs supplied ten of the 17 surplus rows. | Step 1, minimum evidence |

## Implementation plan

1. **Approve** decisions 1–11 or amend them. Merge Phase 2B first, since this depends on it.
2. **3B · Evidence.** Capture sessions for A to C. Add a read-only report of reliability, overlap,
   role coverage and lost evidence to `validate`. It reports statistics by role, never by player.
3. **3C · Method in shadow.** Add a versioned methodology file beside the policy and pure
   functions under `backend/app/judging/`. Read existing evidence, and store nothing. Require
   approved statistics and norms, otherwise return "not evaluated". Print anonymous labels.
4. **3D · Blind trial.** Run a finished window with names hidden. Review contributions, tests and
   exclusions independently. Compare with EA's rating and the group's own view without tuning to them.
5. **3E · First award.** Freeze the version, then open a future window. Trial a month before
   relying on a season.

Tests for 3C, from the Constitution:

- Appearances at a player's own average never change merit. Results alone never change it either.
- Adding an overlapping count, renaming players or relabelling a match afterwards changes nothing.
- Replacing unknown with zero is detected. Disputed values never appear as credit.
- Equal synthetic players win equally often in every role and at every attendance above the
  minimum, within an agreed tolerance.

## What remains unresolved

- **Equal merit across roles is an assumption.** If the average keeper a player is compared with
  is stronger than the average forward, role norms hide it.
- **Unrecorded work stays invisible.** Positioning, marking and organization have no statistic, so
  quiet defending may be undervalued even with validated counts.
- **Opportunity is only partly neutral.** Chances depend on teammates and tactics. Compare rates
  with volumes, since rates reward safe play and volumes reward padding. Whoever missed a
  promotion for personal reasons cannot share its credit. The cap limits this and does not remove it.
- **Ten candidates are few.** Better methods cannot create separation that the matches do not contain.
