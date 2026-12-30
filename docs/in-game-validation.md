# In-game validation procedure

Use private, consented footage from your club. Keep season, squad and archetype
captures separate from **one player's performance in one identified match**.
Only the last belongs in `screens`. Unknowns and missed captures matter.

## Capture a match

1. Before play, decide which matches, roles, statistics and control changes to
   record. Keep a log of every planned capture, even when nobody can record it.
   Pick a recorder and obtain permission. Keep files in ignored `private/` storage.
2. Record the UTC time, season, division, phase and points before kickoff and after
   play. Note who is on "Any" and controls AI teammates, substitutions, role switches, disconnects
   and their minutes. Preserve final score and opponent privately for matching.
3. Record **every** post-match performance tab before leaving the lobby, with the clock time.
   Ask whether anyone left or lost connection. A short video
   covering the planned fields is enough. Capture all consenting participants in
   the plan, including zeros. Start with the [single-match pilot](phase-3b.md#first-batch).
4. With the local database running, collect once if needed. Check the latest match
   time. EA only exposes a recent window. Create a blank form **before** looking
   at API values, including any `evidence` or `validate` report. These commands run
   from the repository root.

   ```sh
   uv run --frozen club-metrics collect
   uv run --frozen club-metrics validate --template private/game-01.json --statistics goals assists shots passes_completed passes_attempted
   ```

   `evidence` and `validate` print values of every stored match, including
   [sealed ones](phase-3b.md#the-seal). While a seal is in place, run them only on a copy
   without those matches.

   Omit `--statistics` for the entire [catalogue](data-inventory.md). Add
   `--match ID` for an earlier match. A second person can look up the ID if necessary.
   The template never overwrites an existing file.
5. Check `match_played_at`, ID and roster against the recording. Stop on ambiguity.
   Add a private `recording_reference` and `notes`. Keep the displayed player name
   and ID unchanged. Remove entries without consent. Set `position_played` from the
   recording and describe switches in notes. Leave an unknown role null.
   Enter whole numbers including genuine zeros. Leave unseen or unreadable counts
   null. Record new labels literally under `other`, for example `"Key Passes": 3`.
   A new label is discovery evidence only. If the phase was seen before kickoff, add
   `"matches": {"MATCH_ID": "league"}` with that phase. Until later collections confirm
   the order of matches, only this links a phase to the newest match.
6. Save the transcription, then compare locally.

   ```sh
   uv run --frozen club-metrics baseline private/game-01.json
   uv run --frozen club-metrics validate
   ```

   Check `unmatched`, `sources`, participation and both source comparisons.
   Save the report, catalogue and input fingerprints, Git revision and recording.
   For a correction, save a new file with the **complete corrected entry** for
   that player. Include all earlier fields you intend to retain. A blank template
   does not erase a prior reading. Set the player ID's entire entry to `null` to
   withdraw it. Keep the original, reason and any disagreement. A phase statement
   follows the [separate baseline format](../README.md#in-game-observations).

## What to test

- Rotate designated controllers while logging who actually performed each action.
  Compare short and full rosters, normal endings and exits. Keep both named counts
  and events. A screen alone can reproduce a team aggregate.
- Seek defenders, holding midfielders, keepers and players switching roles.
  Record interceptions, blocks, tackle types, possession, saves and shots faced.
  Inspect missingness and exclusions separately by role and duration.
- Use scripted friendlies to distinguish candidate codes with different known action
  counts. Keep them separate from ordinary competitive matches.
- `fresh` only means the competitive match and its first collection meet the
  declaration cutoff. A researcher must still establish a blind holdout. A later
  mapping needs a new declaration. A fitting code on an inspected match is exploratory.
- Compare `exact` with `nonzero` where either source is positive. Count zero pairs,
  missing sources, unreadable fields, omitted forms and failures separately.
  `support` counts distinct matches and players with informative pairs per source.
  `by_role` uses EA's role. `by_observed_role` keeps the recorded one separate.

## How much is enough

**No verification threshold is approved.** For one fixed comparison with independent,
identically distributed trials, a true agreement probability of 90% gives
`0.9^29 = 0.0471` for 29 successes out of 29. The exact one-sided 95% lower bound is
`0.05^(1/29) = 0.902`. This concerns agreement in the sampled population. It cannot
establish meaning, attribution, sensitivity on omitted rows or fairness across roles.

If those 29 rows represented only ten independent matches with perfect dependence
within each, the same probability would be `0.9^10 = 0.349`. Three people do not
ensure independence. Testing many codes, trying alternative sums or restarting
after failures also invalidates a single-test interpretation.

Before confirmation, freeze one mapping, population, denominator, sampling plan,
stopping rule and failure policy. Use separate discovery and confirmation matches.
Report repeated players, matches, sessions and clubs. Examine results by role,
control assignment, version and missingness. Check sensitivity to dropping a match
or frequent player. Use uncertainty methods appropriate to the dependence and
account for multiple comparisons. If independent groups are scarce, collect more
or retain uncertainty. Keep all failures visible through revisions.

At seven readable rows per match even a ubiquitous event would take five matches
to reach 29 rows. Blocks occurred on 8/116 exploratory rows, implying roughly
60 matches at the same mix. One keeper cannot supply seven keeper rows per match.
These are workload illustrations only. Prioritize discriminating captures over quotas.
A status change requires a reviewed PR with anonymized evidence and limitations.
