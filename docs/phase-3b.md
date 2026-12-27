# Phase 3B: evidence validation plan

**2026-12-27 · First pilot done, awaiting independent review.** See the [result](#pilot-result).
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

## Workstreams

| # | Question | Can start | Unlocks |
|---|---|---|---|
| [1](#1-stored-baseline) | What do stored matches already show? | Done once, repeat after each collection | Planning |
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

The report uses a read-only snapshot for the matches and season counter. It names nobody.
It reports outfield reliability by statistic for all readable rows and for reconciled rows,
plus lost evidence and outside player counts by role.
Readable, exactly agreeing, unusable and fitted rows are counted separately. Two ranges show the
effect of leaving out one person or match, with role norms kept or measured again. **Neither is a
confidence interval.** A manifest records the club's local row, edition, platform, selection
rules, season snapshot and code version. The fingerprint covers these, the counter value and stored match references and hashes.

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

In the [pilot](#pilot-result) one row's surplus nearly equals the AI players' total, and its events were
not missing. [Video of the first half](#pilot-result) supports the second explanation: that person
controlled the AI teammates and made their passes. This is one untypical match.

**Possible later discovery in scripted friendlies.** Record video and count each person's
passes, shots and tackles separately from those of AI teammates. Give players different targets so that totals
cannot match by accident. Change one condition at a time:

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
does not show who acted. Only the video can.

### 3. Defending and goalkeeping

Pair the performance screens with stored fields for tackles, interceptions, blocks, possession
won, saves and shots faced. A keeper who faced no shots is a valid observation, separate from one
whose shots are unreadable. Blocks appeared on 8 of 116 rows, so ordinary play may take around 60
matches to give 29 examples. Scripted friendlies with agreed shots and blocks are faster for
discovery.

*Fails if* the screen and the field disagree without an explanation declared beforehand, or the
field exists only for some roles. *If no source gives shots faced*, goalkeeping stays unjudgeable
and the [open decision on such roles](judging-methodology.md#owner-decisions-still-open) applies.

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
- **Decision gate:** if defenders and keepers remain out of reach, the owner chooses between a
  panel of other clubs, recognition within supported roles, or no cross-role award.
- **A panel, only if approved:** agree request limits and retention. Match game version,
  competition and human or AI control. Count each person and match once. Keep whole clubs aside to
  test the norm on. Start with a small pilot and stop if keepers remain rare.

*Fails if* norms from one half of the clubs do not fit the other half within the agreed error.

### 6. Decisive matches

Save the phase shown in game with the [baseline command](../README.md#in-game-observations)
**before** kickoff. Its import time is the audit record. A statement added later can still
describe the match, but it cannot show what was known beforehand.

Also record the actual kickoff and final whistle for a few matches. EA gives one time per match. In the
pilot it was about 14 minutes after the kickoff seen on video, so it is not kickoff and is probably
close to the final whistle. A file saved before EA's time may therefore have been saved during play.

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
| During play | Log kickoff, final whistle, roles, switches, exits and who is on "Any". Record gameplay if practical, because only video shows who acted. |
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

**One league match on 27 December 2026, with three people and eight AI teammates.** The owner
supplied nine screenshots. They were transcribed, hashed and imported before the match was
collected, and nothing was corrected afterwards. The match counts for
[technical validation only](judging-methodology.md#approved-decisions). No field changes status.

**Pairing was certain.** One new match appeared. EA's squad list gives the in-game name and overall
rating shown on the final screen for each of the three accounts, and the lobby shows the same accounts
in those slots, two of them partly cut off. EA's season totals before the match equal the screen, and
moved by one loss.

| Person | Statistic | Game screen | EA named | EA events |
|---|---|---:|---:|---:|
| Midfielder A | All seven named counts | same | same | same, where a code exists |
| | Rating | 7.9 | 7.9 | |
| Midfielder B | Passes attempted | 18 | **102** | 18 |
| | Passes completed | 14 | **83** | 14 |
| | Shots | 1 | **2** | 1 |
| | Tackles attempted, completed | 2, 2 | **17, 10** | none |
| | Rating | 7.3 | **6.3** | |
| Striker | Minutes | 93 | **0** | |
| | Goals, shots, passes completed | 1, 2, 15 | **0, 0, 0** | empty |
| | Rating | 7.0 | **3.0** | |

**Midfielder B's surplus nearly equals the AI players' total.** That total is the team column minus the
three people:

| | Passes attempted | Passes completed | Shots | Tackles attempted | Tackles completed |
|---|---:|---:|---:|---:|---:|
| AI players on screen | 82 | 68 or 69 | 1 | 16 | 8 |
| Surplus of midfielder B | 84 | 69 | 1 | 15 | 8 |

Missing events do not explain it, because B's events equal the screen. The striker's lost actions do
not either, because they would raise the surplus to 100 attempted passes. The differences of two
passes and one tackle are unexplained.

**B may have controlled those players.** After seeing the first result, the owner said B was on
"Any", the slot for controlling AI teammates. The lobby screenshot shows B in the LCM slot and "Any"
empty. It has no capture time, so B may have switched afterwards. Both accounts are kept. If the owner
is right, the likely reading is that the game lists actions under each character, while EA's named
count adds them to the account in control. The surplus could then be B's own work, AI actions, or a mix, and totals cannot
separate these. So neither source is established as B's contribution. Events may leave out real work,
and named counts may include work B did not do.

This replaces an earlier reading that AI actions were probably miscredited to B. That reading relied
on the empty slot. Neither row order nor player ID predicts who carries the surplus in 19 stored
sides with exactly one such row.

**The owner's memory fits "Any".** The club's ten earlier matches each have one surplus row. Those
accounts were saved and hashed before the owner was asked who was on "Any", and shown only after the
answer. The owner named two people without assigning matches. The surplus was on one of them in 10 of
10 matches, where a random pick among those playing would give about 2. This is weaker than it looks:
each evening had a single surplus account, so ten matches are about two independent cases, and the
answer rests on memory.

**A person's own numbers.** Events are the candidate for what each person's own character did. In the
pilot they equal the screen for B's passes, shots, goals, assists and successful dribbles. Codes 164
and 229 + 230 also gave both midfielders' completed tackles. That was noticed afterwards, and on stored
reconciled rows with any tackle, code 164 equals the named count in 58 of 64. Attempted tackles, saves
and the rating exist only as named values, so on a surplus row they need the screen. The game
shows the 18 passes under B's own character.

**Video of the first half shows B making those passes.** B had recorded it. A separate session, told
none of the statistics, logged every action and locked the log before it was compared here.

| Kicks in the first half | Number | Under B's marker | Power bar filled before the kick |
|---|---:|---:|---|
| Passes by AI teammates | 40 | 40 | 39, and 1 as the ball was struck |
| Passes by B's own character | 9 | 9 | 9 |
| Passes and crosses by the other two people | 23 | 0 | 0 |
| Clearances by AI teammates | 2 | 0 | 0 |

The game fills that bar while the person recording holds a kick button. An automatic measurement
agreed on all of these except the one borderline pass. The log also equals the half-time screen for B,
with 9 passes, all completed, and 1 shot on target. For the team it has 76 passes, crosses and keeper
throws or kicks against 75 on screen.

So in this half events describe B's own character, and the surplus is probably what B did through the
AI teammates. Four limits remain. EA gives no half-time numbers, so its totals were not tested
directly. That the marker shows control is an inference, though the bar supports it. The logger's own
repeat was not blind. Tackles do not match, with 2 logged for B against 0 on screen, and 26 against 13
for the team, so video cannot check them until the game's definition is known.

**This match was not typical, and must not set expectations.** The owner says that a person on "Any"
normally controls only two or three center-backs, because seven or more people play. The surplus in
the club's stored matches shrinks accordingly, but stays most of that person's named passes:

| People with recorded time | Matches | Mean surplus passes attempted | Mean passes in events | Mean surplus tackles won |
|---|---:|---:|---:|---:|
| 7 or 8 | 6 | 27 | 12 | 2 |
| 5 or 6 | 4 | 45 | 16 | 6 |
| 2, the pilot | 1 | 84 | 18 | 8 |

Use the pilot to learn how EA records things. Use normal line-ups to learn how much it matters.

**EA lost the striker's match.** The row has zero seconds and an exit marker, and the team's only
goal belongs to nobody. The club's other two zero-second rows carry the same marker. The owner,
asked afterwards, believes the striker left after about the 80th minute. If so, EA discarded most of
a match. Other exits in the stored matches kept the time played until then. The game shows the
character's full match, so AI may have played the end, and who scored the goal is unknown.
`evidence` now reports such rows as undecided instead of "did not play".

**Availability.** *Available* means a named field, subject to the errors above.

| Shown in the game | In EA's data |
|---|---|
| Goals, assists, shots, passes, tackles, minutes, rating | Available |
| Pass and tackle accuracy | Derivable from the counts |
| Successful dribbles | Derivable from code 174. Both readable rows were exact. Still inferred. |
| Shots on target | Code 217 agreed for A. B's only shot was on target in the game and off target in the event. |
| Dribbles attempted | No field. 174 + 105 + 106 + 107 gives both readings, but was found afterwards and two rows fit many sums. Exploratory. |
| Possession won and lost | Known codes failed on both rows |
| Fouls, offsides | All zero, so this match tests nothing |
| Distance, sprint distance, heat map | Unavailable. No stored EA response has such a field. The heat map is an image without values. |
| AI players' names, ratings and actions | Unavailable |

**Progression.** The game showed Division 1 and 0 of 22 points before and after, and remaining chances
falling from three to two. EA's division code stayed at 2, as in the
[earlier pairing](phase-2b.md#scope-checks). Its leaderboard points did not move and are a different
number. **No EA response contains the chances or the phase.** Both must come from the screen. The
season totals recorded the loss. The members' totals kept B's surplus and missed the striker's goal.

**Feasibility: change the procedure first.** Pairing and blind transcription worked. These did not:

- No declaration was saved before kickoff, and the screenshots carry no capture time.
- One of six performance tabs was captured, so defending and passing detail went untested.
- Nobody logged who was on "Any" or when the striker left. Both rest on memory, and the video ends at
  half-time.
- `validate` compares whole numbers only. The rating differences were compared separately.

**Next, after review.**

1. The owner decides whether [work done through AI teammates](judging-methodology.md#owner-decisions-still-open)
   counts.
2. Repeat with a declaration, every tab, the AI players' screens, and the clock time of the final
   whistle and of any exit. Record who is on "Any" at kickoff and any change.
3. Compare a match with someone on "Any" and one with nobody on it, both with AI teammates. Only video
   shows which actions the person performed.

Steps 2 and 3 need normal line-ups of seven or more people. One match cannot show how often any of this
happens.

## January window

The first monthly window covers 1–31 January 2027, whether or not a method is ready. It promises no
award. Some evidence cannot be recovered later, so agree this manual routine with the squad:

- **Matches.** EA serves about ten recent matches per category. Collect after each session, before
  ten more of one category are played.
- **Season counter.** Collect just before the first match of the month and after the last one, to
  [measure coverage](#7-lost-evidence-and-continuity).
- **Stakes.** Save the phase before kickoff and confirm it by match ID afterwards, as in the pilot.
- **Roles.** Note usual role, role played, requested cover and the club need.

Anything missed stays unknown and costs nobody merit. December matches stay out of the January
window and remain evidence for the annual award.

## What each result allows

| Result | Then |
|---|---|
| Attribution fails for a field | It stays disputed. No method change can restore it. |
| Attribution passes, defending or goalkeeping does not | Cross-role awards stay deferred. Recognition within supported roles would be a new award and needs approval. |
| All roles measured, norms missing | Descriptive reports only. No cross-role comparison. |
| Everything passes review | The [blind trial](judging-methodology.md#prerequisites-for-scoring) may follow once the owner has approved and frozen the rules |

Every status change needs a reviewed PR with anonymized evidence. Approval of this plan is not
approval of a statistic, a threshold or an award.
