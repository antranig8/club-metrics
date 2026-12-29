# Phase 3B: evidence validation plan

**2026-12-28 · Current phase. [Stored matches come first](#archive-first).** Manual captures fill only
the gaps they leave. The [first pilot](#pilot-result) was independently checked for feasibility.
Statistics move through the [reliability tiers](judging-methodology.md#approved-decisions) of
decision 14. None has reached the validated tier, so no real appearance can earn merit yet.
The [methodology](judging-methodology.md#questions-for-evidence) lists what each workstream
unlocks. The [in-game procedure](in-game-validation.md) explains how to capture and compare a
match. The first monthly window [opens on 1 January](#january-window).

## Scope

| Within the current permission | Needs separate permission |
|---|---|
| Manual collection for the intended club | Collecting any other club, even once |
| Private, consented captures by club members | A worker, schedule or hosted collection |
| Rows already stored, including opponents in those matches | Third-party datasets |
| Synthetic tests | Sharing named results, even inside the group |

Keep recordings, declarations with identities and reports in ignored `private/` storage. Publish
only anonymized totals through a reviewed PR.

## Rules for every test

1. **Declare first.** Write down the question, population, matches or sessions, comparison,
   failure rule and stopping point before seeing any EA value. A new mapping also needs a new
   catalogue date.
2. **Separate discovery from confirmation.** A match that suggested an idea cannot confirm it.
3. **Count sessions, not rows.** Matches played together and people seen repeatedly are related.
   Identify each match and player within edition and platform. Link copies and additional views
   to the same observations. Preserve revisions, resolve conflicts and count each action once.
4. **Keep failures.** Missed captures, unreadable fields and withdrawn consent stay in the count.
   Do not restart a batch because it failed.
5. **One repeatable failure is enough** to rule a field out for that setup. Successes in other
   setups do not average it away.

No threshold is approved. The owner chooses a tolerable error first, and the sample follows.
First define what counts as an informative session and as an error. If every one of a fixed
number of independent sessions then passes, the true share of failing sessions could still be as
high as this, with 95% confidence:

| Sessions without an error | 5 | 10 | 20 | 30 | 59 |
|---|---|---|---|---|---|
| Failure rate not ruled out | 45% | 26% | 14% | 10% | 5% |

This covers one yes-or-no question. The same players returning, or several fields tested at
once, need their own allowance.

## Archive first

**Declared 2026-12-28, before anyone working on the method viewed a value of the later matches.** The
archive can refute a reading of EA's data and measure several inputs of the
[candidate method](phase-3c.md). It cannot show who performed an action, so it validates no statistic
by itself (decision 14). Nothing here ranks, scores or compares club members.

| Stored league matches | Matches | Sessions | Use |
|---|---:|---:|---|
| 24 and 25 December | 10 | 2 | Discovery. They suggested every reading below. |
| 27 December, the pilot | 1 | 1 | Research only |
| From 28 December UTC | 7 | 1 | **Sealed** |

No playoff is stored. A session ends with a break of more than three hours.

### The seal

Only the number, category and times of the sealed matches have been read. The
[readiness report](../scripts/evidence_readiness.py) only counts them, unless `--open-sealed` runs
the frozen checks. `evidence` and `validate` have no such limit. Do not run them on the main archive until the seal is lifted. Squad
members may know their own results. The seal covers whoever designs or assesses the checks.

### Frozen checks

The code is `archive_checks`. The same checks on the opened matches:

| Check | Opened matches | If it fails once |
|---|---:|---|
| Goals, shots and assists agree between EA's two sources wherever completed passes do | 38, 60 and 29 of all nonzero pairs | Ordinary rows are not safe either, and need the same treatment as surplus rows |
| A side with fewer than eleven people and no zeroed row has exactly one pass surplus | 17 of 17 | The surplus is not simply the account on ANY |
| A full side has none | 1 of 1 | Same |
| Events, with named goals on the surplus row, rebuild the score | 16 of 16 | Goals are lost or moved in a way nobody has described |
| Codes 217 = 13 + 18, 157 = 36 + 37, 219 = 99 to 103 | 70, 35 and 81, all | That code loses its proposed meaning |

- **The score check leaves out matches with a zero-time record.** That limit was added after it failed
  on the pilot, where the striker's record and goal were lost, and before the seal is opened.
- **One failure refutes "always".** The result is reported whatever it is. No check is changed or repeated.
- **Passing proves little.** Seven matches of one evening are [one session](#rules-for-every-test), which
  leaves a failure rate of up to 95% open. No status changes.

### What the archive can give the method

| Input | Opened matches show | Still missing |
|---|---|---|
| Role references (decision 16) | Forwards and midfielders: 22 and 25 opponents in 11 matches. Averages are known to 0.15–0.30 of a spread, for each statistic. **Defenders: 5 opponents in 2 matches. Keepers: 1.** | About 45–65 matches for an error of 0.1. Defenders and keepers are out of reach this way. |
| Size of recording errors | 81 ordinary rows: goals, shots and assists never differ, passes hardly. 17 surplus rows: 1.4–1.6 spreads on those three, over 11 on passes. | Both sources can be wrong together. Only an independent record shows that. |
| Who was on ANY (decisions 11 and 17) | One surplus row on each short side suggests who | A note of who it was |
| Errors shared by a session, likeness of its matches | Nothing usable from three sessions | More sessions |
| Lost records | 3 zero-time club rows | Causes, and a season counter noted at both ends of a window |
| Stakes | Inferred phases only | The phase, saved before kickoff |
| Role weights, unmeasured work | Nothing. **Never fit them to results, ratings or who ought to win.** | Owner judgment and video |

**Recording errors are not evenly spread noise.** The candidate method gives every match one normal error.
Here nearly all disagreement sits on one identifiable row per short side. *Proposed, for a synthetic
test before any use:* keep the error small for ordinary rows and treat a surplus row as ANY with
unconfirmed credit, which the method already defers on. No new rule is needed.

### Order of work

1. **Independent review** of the frozen checks and the seal.
2. **Open once.** Run the checks on the main archive with a login that can only read, and keep the output
   private. Publish anonymized totals in a PR, including failures.
3. **Pair the [three stored summaries](#unpaired-screens)** by the rule written beforehand, and test the
   [possession hypotheses](#possession). The frozen checks leave these codes unread.
4. **Lift the seal** in that PR and repeat the readiness report on all matches.
5. **Repeat after each further session.** Seal it first if a check still needs unseen matches.
6. **Set experimental inputs** from opponents and unnamed totals, and rerun the synthetic scenarios with
   them. Bring the sizes to the owner. Nothing is approved by measurement.

**Manual evidence stays supplementary:** one line per match on who was on ANY, the phase before kickoff,
and performance tabs of defenders and keepers. The [batch plan](#first-batch) applies only where these
leave attribution open.

**The phase ends** when each statistic proposed for merit has an independently confirmed owner of the
action, every material role has a reference or is declared unsupported, and errors, losses and stakes
are measured or named as gaps. Until then every real window is *undetermined*, and the
[blind trial](judging-methodology.md#prerequisites-for-scoring) stays blocked.

## Workstreams

| # | Question | Can start | Unlocks |
|---|---|---|---|
| [1](#1-stored-baseline) | What do stored matches already show? | [Now](#archive-first), then after each collection | Planning, inputs of the method |
| [2](#2-personal-attribution) | Do recorded actions belong to the person? | Now, with consenting players | Everything else |
| [3](#3-defending-and-goalkeeping) | Which statistics measure defending and goalkeeping? | Now | Any award with those roles |
| [4](#4-roles-played) | Is the listed role the role played? | Now, in the same captures | Role comparison |
| [5](#5-role-norms) | Can we learn what is normal for each role? | Estimate now. Outside clubs need permission. | Cross-role awards |
| [6](#6-decisive-matches) | Can stakes, opponents and contributions to success be recorded? | Now | Context and achievements |
| [7](#7-lost-evidence-and-continuity) | Who loses evidence, and how much of a season is stored? | Now | Evidence standard, deferral rules |
| [8](#8-overlapping-credit) | Which statistics count the same action? | Now | One credit per action |

### 1. Stored baseline

With the local database running, from the repository root:

```sh
uv run --frozen python scripts/evidence_readiness.py > private/readiness.json
```

The report uses a read-only snapshot for the matches and season counter. It names nobody. It reports
outfield reliability by statistic for all readable rows and for reconciled rows, plus lost evidence
and outside player counts by role. Readable, exactly agreeing, unusable and fitted rows are counted
separately. Sealed matches are only counted. Two ranges show the effect of leaving out one person or match, with
role norms kept or measured again. **Neither is a confidence interval.** A manifest records the club's local row,
edition, platform, selection rules, season snapshot and code version. The fingerprint covers these,
the counter value and stored match references and hashes. The report includes the pilot for
technical analysis. Zero-time club rows appear separately in `lost_evidence.unrecorded_by_role` and
never enter the reliability estimates.

First result, from ten matches and 68 of the club's rows from ten people:

- **Reliability is too uncertain to use.** The rating gives 0.20, with 0.12–0.28 when one person
  or match is left out. Completed passes give 0.62, and 0.05 on reconciled rows. Leaving out
  one match and measuring norms again moves the 0.62 anywhere from 0.37 to 0.71.
- **Reconciled does not mean exact.** Of 58 reconciled rows, one still differs on completed
  passes and five on attempted passes.
- **Lost evidence is concentrated.** Two people account for all ten non-reconciled club rows.
  Eight are midfield rows. One person has no reconciled row.
- **Roles are thin.** There are 28 forward, 29 midfield and 11 defender rows, and no keeper. No
  opponent appears twice.

The report now also covers own-pro opportunity and the possession codes. Run again on the same ten
matches and the pilot, it gives the figures under [possession](#possession). With the pilot,
completed passes fall from 0.62 to 0.39, which shows again how little these estimates can carry.

An independent recount reproduced the rating and passing estimates and ranges. These
associations cannot establish individual credit.

*Stop:* never raise a statistic's status from this report. *Next use:* sample sizes, then
repeated estimates once attribution is settled.

### 2. Personal attribution

Seventeen of 116 rows show many more passes in the named field than in events. The leading
explanations predict different things:

| Explanation | Named count | Event count |
|---|---|---|
| AI teammates are credited to a designated account | Own actions plus AI actions, and it moves when that account changes | Own actions only |
| One person controlled several players | Everything they did | Everything they did, or only part |
| Events are missing | Own actions | Fewer than own actions |

In the [pilot](#pilot-result) one surplus nearly equals the other eight characters' combined
counts for several fields. Video supports manual control across characters for many first-half
passes. It does not establish which actions the named fields aggregate.

**Does the controller of AI teammates do less with their own pro?** The stored matches cannot say.
An earlier version of this page gave a ratio of 1.03. **It is withdrawn.** It guessed the controller
from the surplus of named over event passes, and few event passes raise that surplus by themselves.
It also settled ties by the higher rate and dropped matches without a pass. The report now counts
ties and exclusions and keeps true zeros, but the choice of controller stays circular. In
[simulations](phase-3c.md#any-and-lost-opportunity) a loss of 10–20% already matters. *Hypothesis for
later matches:* the own pro of whoever is on ANY completes fewer than 0.9 times the passes of others
in the same role. Test it only with a separate record of who was on ANY, from video or a note.

**Possible later discovery in scripted friendlies.** Record video and count each person's passes,
shots and tackles separately from those of AI teammates. Give players different targets so that
totals cannot match by accident. Change one condition at a time:

1. Every slot filled by a person, if eleven consenting players are available. Otherwise skip it,
   and draw no conclusion about full teams.
2. The same people with one slot open.
3. The same open slot with nobody on "Any", then with another person on it. Keep the captain the same,
   then change only the captain.
4. One planned exit, agreed beforehand by everyone in the match.

**Confirmation, in competitive matches.** Freeze one explanation. Record later sessions with
ordinary play and compare them once. Friendlies may be recorded differently, so they cannot
confirm anything about league matches.

*Fails if* a person is repeatedly credited with actions they did not perform, or loses actions
they did. The field then stays disputed in that setup. *Passes only* for the setups tested, with
the tolerable error the owner chose. A screen that matches one source shows what EA displays. It
does not show who acted. Video can support attribution if control indicators are understood.

### 3. Defending and goalkeeping

Pair the performance screens with stored fields for tackles, interceptions, blocks, possession
won, saves and shots faced. A keeper who faced no shots is a valid observation, separate from one
whose shots are unreadable. Blocks appeared on 8 of 116 rows, so ordinary play may take around 60
matches to give 29 examples. Scripted friendlies with agreed shots and blocks are faster for
discovery.

*Fails if* the screen and the field disagree without an explanation declared beforehand, or the
field exists only for some roles. *If no source gives shots faced*, goalkeeping stays unjudgeable
and [cross-role ranking](judging-methodology.md#approved-decisions) waits under decision 16.

#### Possession

Whether lost possession and slow attacks cost teammates, and whether build-up is credited to whoever
finishes, is an open hypothesis about every role. No stored statistic measures lost possession for
a person yet. What the 22 stored team sides and 123 player rows show:

| Check | Result | Reading |
|---|---|---|
| A side's codes 105 + 106 + 107 against the other side's 108 + 109 + 110 | Correlation 0.70 | Both probably concern possession changing hands |
| A player's 105 + 106 + 107 against their failed passes, code 216 | Correlation 0.14 | These codes probably leave failed passes out |
| Game screens of the pilot | Possession lost was never below failed passes | The game probably counts them |

**Two hypotheses, declared 2026-12-28.** On the game's screen, a character's *possession lost*
equals:

1. codes 216 + 106, which fits both readable pilot players, or
2. codes 216 + 105 + 106 + 107, which fits one of the two.

They came from looking at the pilot, so the pilot cannot confirm them. The correlations use both
sides of each match and repeat players, so they suggest hypotheses and test none. Test both on every readable
player of matches played after this date, transcribed before viewing EA's codes. One unexplained
mismatch rejects a hypothesis for that setup. The catalogue keeps *contradictory* until then. No
combination fits *possession won*. Even a confirmed count would not say how costly a loss was, or
whether the pass was worth the risk. It needs video, and context on what followed.

### 4. Roles played

Before looking at EA's label or any statistic, record for each player:

- the position played, any switch, and the minutes in each
- their usual role, stated in advance
- whether covering another role was requested or their own choice
- who controlled spare players
- whether a midfielder held or attacked, because EA gives both one label

Then compare with EA's label. For cover, state what the club needed beforehand and describe
afterwards what the player did to meet it. Only successful, evidenced cover can earn credit, and
playing several positions proves nothing by itself. EA supplies no position map, so keep any
position or heat map screen the game shows. The simulated cost of unfamiliarity is an assumption.

*Fails if* labels are wrong often enough to matter for the result, using the agreed error, or if
switches within a match are common. Those appearances then have an unknown role. Never correct a
label from a player's statistics, because that would build the answer into the comparison.

### 5. Role norms

An outside norm needs many different people. As an illustration, 107 people seen once per role
would take roughly 50 matches for forwards or midfielders, 214 for defenders and 1,070 for
keepers at the stored rate. That is a planning figure under assumed reliability, not a quota.
Review feasibility at fixed checkpoints instead. Opponents of one club also reflect whoever that
club is matched with.

- **Within current permission:** update the rate after each collection. Measure spread as well as
  averages, and whether opponents of different strength give different norms.
- **Decision gate:** decision 16 approves a hybrid of club and outside evidence, and no new access.
  If defenders and keepers remain out of reach, the owner chooses between a panel of other clubs,
  recognition within supported roles, or no cross-role award. The
  [simulated references](phase-3c.md#role-references) show what each source adds.
- **A panel, only if approved:** agree request limits and retention. Match game version,
  competition and human or AI control. Count each person and match once. Keep whole clubs aside to
  test the norm on. Start with a small pilot and stop if keepers remain rare.

*Fails if* norms from one half of the clubs do not fit the other half within the agreed error.

### 6. Decisive matches

Save the phase shown in game with the [baseline command](../README.md#in-game-observations)
**before** kickoff. Its import time is the audit record. A statement added later can still
describe the match, but it cannot show what was known beforehand.

Also record the actual kickoff and final whistle for a few matches. EA gives one time per match. In
the pilot it was about 14 minutes after the kickoff seen on video, so it is not kickoff and is
probably close to the final whistle. Decision 12b assigns a match to a month by its actual end, so
confirm this before relying on EA's time near midnight Eastern Time on the first of a month. A file
saved before EA's time may therefore have been saved during play.

*Fails if* phases are missed often, or more often after certain results. Count every league
match, recorded or not. How to treat matches with unknown stakes is an
[open decision](judging-methodology.md#owner-decisions-still-open).

**Opponents.** Record any strength or division the game shows before kickoff. EA's rating is
fetched after the match and may already reflect it, so it cannot serve as pre-match evidence.

**Achievements.** When a promotion or title happens, save when, and which matches led to it. A
player's contribution is what they did in those matches. Being present is not a contribution.

### 7. Lost evidence and continuity

Report privately who loses evidence by role, person, exit and session. EA only serves recent
matches, so anything not collected in time is lost. A missing match is not a poor or a missed
one.

**Coverage of a window is unknown.** EA's season counter and the stored history cover different
periods, and the start of EA's season is not verified. The report shows both and compares
neither. To measure coverage, note the counter and the time at the start and end of a declared
period, then compare the increase with the matches stored in between.

*Fails if* losses follow a role, a person or a result. The lost-record check cannot correct for
that, and the owner should expect deferred awards. *Before the annual award*, state the covered
window and test whether the gaps could change the result. Continuous collection would help and
needs separate approval.

**Short play and exits.** Matches that ended early and partial play count. Compare
discrepancies and results by playing time, role and exit. A minimum time may be proposed only if
short play proves misleading.

### 8. Overlapping credit

List every pair of statistics that can describe the same action. An assist is normally also a
completed pass. A goal is also a shot. Check on video whether one action raises both counts, then
measure how strongly fields move together within each role.

*Fails if* overlap cannot be separated. Only one of the two may then earn credit.

## First batch

**One ordinary competitive match** of the intended club, within the existing [permissions](#scope).
The pilot tests whether the procedure is practical. It cannot validate a statistic, establish
individual credit or serve as a confirmation match. Disagreeing sources do not make it a failure.

| When | Do |
|---|---|
| Before kickoff | Agree consent, withdrawal and a recorder. Save the declaration below. |
| During play | Log kickoff, final whistle, roles, switches, exits and who is on "Any". Record gameplay if practical to check control. |
| Before leaving the lobby | Capture the performance tabs of consenting players and any position screen. |
| After play | Collect once, create the blank form, confirm match ID, time and roster, and transcribe **before viewing any EA value**. Then compare. The [procedure](in-game-validation.md#capture-a-match) has the commands. |
| Then stop | Write the private feasibility record. Plan nothing further until it is reviewed. |

**Declaration.** With the database running, save this with `club-metrics baseline` before kickoff.
The import time shows what was known beforehand. Leave out `phase` if the game does not show it.
`classify` reads only `observed_at` and `phase`. The rest is stored as written. It may not link
the phase to the newest match by itself, so confirm it in the
[transcription](in-game-validation.md#capture-a-match) afterwards.

```json
{
  "observed_at": "2026-12-28T20:10:00Z",
  "phase": "league",
  "pilot": {
    "match": "next league match",
    "recorder": "A",
    "consenting": ["A", "B"],
    "on_any": "B",
    "statistics": ["goals", "assists", "shots", "passes_completed", "passes_attempted"],
    "stakes": {"division": null, "points": null, "opponent_shown": null},
    "roles": {
      "A": {"usual": "midfielder", "planned": "defender", "requested": true, "club_need": "no defender online"}
    },
    "unusable_if": ["match cannot be paired", "EA values seen before transcription"]
  }
}
```

**Feasibility record.** Keep it short and private:

- Minutes spent capturing, transcribing and comparing
- Players and fields planned, captured and readable
- Whether pairing was certain and transcription stayed blind
- Agreement and conflict per source, and EA's role against the role observed
- What could not be observed, and withdrawals
- One conclusion. Repeat as is, change the procedure first, or stop.

Scripted friendlies and confirmation batches are outside this pilot.

### Pilot result

**One league match on 27 December 2026, three human starters and eight other characters.** The
owner supplied nine screenshots, eight distinct images. The preserved transcription predates
the API import. The match-linked form followed it. The match counts for
[technical validation only](judging-methodology.md#approved-decisions). No field changes status.

**Pairing is strongly supported.** One new match appeared. EA's squad list gives the name and
overall rating shown on the final screen for each of the three accounts, and the lobby shows the
same accounts in those slots, two of them partly cut off. EA's season totals before the match equal
the screen, and moved by one loss. The screens lack a match ID and capture time. The association and
the recorder's blindness cannot be proved from hashes or import order.

| Character | Statistic | Game screen | EA named | EA events |
|---|---|---:|---:|---:|
| Midfielder A (RCM) | Goals, assists, shots, passes attempted/completed, tackles attempted/completed | 0, 1, 1, 29/20, 7/3 | same | first five agree |
| | Rating | 7.9 | 7.9 | |
| Midfielder B (LCM) | Passes attempted | 18 | **102** | 18 |
| | Passes completed | 14 | **83** | 14 |
| | Shots | 1 | **2** | 1 |
| | Tackles attempted, completed | 2, 2 | **17, 10** | attempts unknown, 2 by candidate codes |
| | Rating | 7.3 | **6.3** | |
| Striker | Playing time | 93 minutes | **0 seconds** | |
| | Goals, shots, passes completed | 1, 2, 15 | **0, 0, 0** | empty |
| | Rating | 7.0 | **3.0** | |

**Midfielder B's surplus nearly equals the remainder.** Subtract the three selected characters
from the team, regardless of who controlled them. Completions are inferred under nearest-percent
rounding. For passes, 117 or 118 of 147 round to 80%, and the selected three account for 49.

| | Passes attempted | Passes completed | Shots | Tackles attempted | Tackles completed |
|---|---:|---:|---:|---:|---:|
| Other eight characters combined | 82 | 68 or 69 | 1 | 16 | 8 |
| Surplus of midfielder B | 84 | 69 | 1 | 15 | 8 |

**None of the three predictions recorded before API inspection fit exactly.** B's named passes
exceed the screen, while event passes agree. Simple event loss predicts the opposite. Adding all
eight characters misses by two pass attempts and one tackle attempt. Adding the striker too
would give 100 extra passes. Partial transfers after an exit, autonomous play, differences in
event definitions or reporting errors could coexist. The revised account-versus-character
explanation was developed after inspection.

**B may have controlled those players.** After seeing the first result, the owner said B was on
"Any", the slot for controlling AI teammates. The lobby screenshot shows B in the LCM slot and "Any"
empty. It has no capture time, so B may have switched afterwards. Both accounts are kept. If the
owner is right, the likely reading is that the game lists actions under each character, while EA's
named count adds them to the account in control. The surplus could then be B's own work, AI actions,
or a mix, and totals cannot separate these. So neither source is established as B's contribution.
Events may leave out real work, and named counts may include work B did not do.

This replaces an earlier reading that AI actions were probably miscredited to B. That reading relied
on the empty slot. Of 19 sides with one completed-pass surplus above two, four recipients had
the lowest positive-time player ID and three the highest. Neither extreme is a rule. PostgreSQL
JSONB does not preserve object key order, so stored iteration cannot test EA's original row order.

**The owner's memory fits "Any".** The club's ten earlier matches each have one surplus row.
The saved predictions match the raw data. The owner reportedly answered before seeing them,
naming two people without assigning matches. The surplus was on one of them in 10 of
10 matches. Uniform picks among positive-time rows give 2.27 expected hits. This comparison
assumes interchangeable players. The recipients cluster by evening (four and six matches), and
role, roster and habitual assignments can explain clustering. Independence is unestablished.

**Character-level counts.** Events are a candidate for what each person's own character did. In the
pilot they equal the screen for B's passes, shots, goals, assists and successful dribbles. Codes 164
and 229 + 230 also gave both midfielders' completed tackles. That was noticed afterwards, and on
stored reconciled rows with a nonzero comparison, code 164 equals the named count in 58 of 64, and
229 + 230 in 55 of 64. No candidate establishes individual credit. Attempted tackles, saves and the
rating have no validated event counterpart.

**First-half video supports manual control.** The recorder was identified as B. A separate
session logged actions before comparison. The table summarizes the log.

| Kicks in the first half | Number | Under B's marker | Power bar filled before the kick |
|---|---:|---:|---|
| Passes by other characters outside the three starters | 40 | 40 | 39, and 1 borderline |
| Passes by B's own character | 9 | 9 | 9 |
| Passes and crosses by the other two people | 23 | 0 | 0 |
| Clearances by other characters | 2 | 0 | 0 |

An independent check sampled the lower-right bar at 30 fps from 1:00 to 8:00. Green fill
above 4% in the 0.4 seconds through each logged kick appeared on 39/40 other-character passes,
9/9 by B's character and 0/23 passes or crosses by the other people. Moving the window 0.1 s
later catches the borderline pass but also two kicks by other people. This is a control proxy,
without a direct input trace. The log agrees with B's half-time screen on nine completed passes
and one shot on target. Team passes, crosses and keeper distributions total 76 against 75 shown.

The recording supports manual passes through multiple characters. It cannot reconcile the full-match
surplus or show whether EA separates manual from autonomous play. There are no half-time API totals.
The marker interpretation is inferred. The logger's own repeat was not blind. Tackles do not match,
with 2 logged for B against 0 on screen, and 26 against 13 for the team, so video cannot check them
until the game's definition is known.

**This match was not typical, and must not set expectations.** The owner says that a person on "Any"
normally controls only two or three center-backs, because seven or more people play. The surplus in
the club's stored matches shrinks accordingly, but stays most of that person's named passes:

| People with recorded time | Matches | Mean surplus passes attempted | Mean passes in events | Mean named tackles made minus code 164 |
|---|---:|---:|---:|---:|
| 7 or 8 | 6 | 27 | 12 | 2 |
| 5 or 6 | 4 | 45 | 16 | 6 |
| 2, the pilot | 1 | 84 | 18 | 8 |

Use the pilot to learn how EA records things. Use normal line-ups to learn how much it matters.

**The striker's participation survived in some sources only.** The video log includes eight
first-half striker passes under another person's marker. The final character screen shows 93
minutes and a goal. EA stored zero seconds, eight zero counts, empty event buckets, rating 3.0
and `userResult=11`. No player row accounts for the team goal. Both member endpoints added
one appearance and no goal. The owner recalls an exit around minute 80. The time, cause of
data loss and controller at the goal remain unknown.

The two earlier zero-time club rows also carry 11. All eight positive-time rows with a nonzero
flag were opponents with code 6, eight zero counts and active events. Some lasted almost the
whole recorded match. These are different patterns, not verified exit types. Keep such gaps
visible. Zero-time participation is ordinarily undecided. The specific pilot exclusion applies
to all three participants regardless of time, without deleting history.

**Availability.** *Available* means a named field, subject to the errors above.

| Shown in the game | In EA's data |
|---|---|
| Goals, assists, shots, passes, tackles, rating | Available |
| Minutes | EA reports seconds, consistent with the displayed minutes for both midfielders. The striker's time is missing in practice. |
| Pass and tackle accuracy | Derivable from the counts |
| Successful dribbles | Derivable from code 174. Both readable rows were exact. Still inferred. |
| Shots on target | Code 217 agreed only on A's zero. B's shot was on target on screen, but the events gave 218 instead of 217. |
| Dribbles attempted | No field. 174 + 105 + 106 + 107 gives both readings, but was found afterwards and two rows fit many sums. Exploratory. |
| Possession won and lost | Known codes failed on both rows |
| Fouls, offsides | All zero, so this match tests nothing |
| Distance, sprint distance, heat map | Unavailable. No stored EA response has such a field. The heat map is an image without values. |
| AI players' names, ratings and actions | Unavailable |

**Progression.** The game showed Division 1 and 0 of 22 points before and after, and remaining
chances falling from three to two. EA's division code stayed at 2, as in the [earlier
pairing](phase-2b.md#scope-checks). Its leaderboard points did not move and are a different number.
No field in the stored EA responses establishes remaining chances or the phase. The season record
moved by exactly this loss and its goals. It cannot verify a general division mapping, phase
transition or advance knowledge of stakes. The members' totals added B's surplus, so they cannot
independently verify attribution.

**Feasibility: change the procedure first.** Pairing and blind transcription worked. These did not:

- No declaration was saved before kickoff, and the screenshots carry no capture time.
- One of six performance tabs was captured, so defending and passing detail went untested.
- Nobody logged who was on "Any" or when the striker left. Both rest on memory, and the video ends at
  half-time.
- `validate` compares whole numbers only. The rating differences were compared separately.

**Next, after review.**

1. Establish which source isolates each person's own pro. [Decision 11](judging-methodology.md#approved-decisions)
   leaves work through other characters out of initial award scoring. That settles the policy, not
   the accounting. Keep both sources and the surplus for research.
2. For a separately agreed follow-up, prioritize a declaration, actual kickoff controls, changes,
   exits, full-match video and character summaries. Add detailed tabs for fields under test.
3. Compare similar ordinary line-ups with and without ANY. Vary the controller while keeping
   captain and open slots comparable. Prefer the club's usual seven or more people for relevance.
   Report missing footage and failed pairings. A single comparison cannot establish frequency.

### Unpaired screens

The owner also supplied a lobby and three match summaries from a larger squad. They were transcribed
privately before any EA value from after the pilot was viewed, and the pairing rule was written down
first: exactly one later match with the same goals, a clock within one minute and a stored time
within the 15 minutes before the file. No pairing has been attempted. Until one succeeds they are
exploratory, and future matches may have no screens at all. The stored times of later matches have since
been read for [planning](#archive-first), so the time condition of the rule is no longer blind. Goals and
clock are.

## January window

The first monthly window covers 1–31 January 2027, whether or not a method is ready. It promises no
award. Some evidence cannot be recovered later, so agree this manual routine with the squad:

- **Matches.** EA serves about ten recent matches per category. Collect after each session, before
  ten more of one category are played.
- **Season counter.** Collect just before the first match of the month and after the last one, to
  [measure coverage](#7-lost-evidence-and-continuity).
- **Stakes.** Save the phase before kickoff and confirm it by match ID afterwards, as in the pilot.
- **Roles.** Note usual role, role played, requested cover and the club need.

Anything missed stays unknown and costs nobody merit. December matches stay out of January.
Reliable, attributable competitive evidence may support the annual award, except the technical
pilot.

## What each result allows

| Result | Then |
|---|---|
| Attribution fails for a field | It stays disputed. No method change can restore it. |
| Attribution passes, defending or goalkeeping does not | Cross-role awards stay deferred. Recognition within supported roles would be a new award and needs approval. |
| All roles measured, norms missing | Descriptive reports only. No cross-role comparison. |
| Everything passes review | The [blind trial](judging-methodology.md#prerequisites-for-scoring) may follow once the owner has approved and frozen the rules |

Every status change needs a reviewed PR with anonymized evidence. Approval of this plan is not
approval of a statistic, a threshold or an award.
