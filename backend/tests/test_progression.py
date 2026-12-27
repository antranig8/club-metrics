"""Phase inference on synthetic seasons. The simulator below is written separately from the
rules under test and also decides what the inference may not know."""

import random
from datetime import UTC, datetime, timedelta

import pytest
from app.judging.progression import (
    LEAGUE,
    PHASES,
    PROMOTED,
    PROMOTION,
    RELEGATED,
    RELEGATION,
    Chain,
    Counters,
    infer,
)
from app.judging.timeline import LeagueMatch, Reading, build_segments

START = datetime(2026, 12, 1, tzinfo=UTC)
LETTERS = {"W": "win", "D": "draw", "L": "loss"}


def results(text: str) -> list[str]:
    return [LETTERS[letter] for letter in text]


def simulate(text: str) -> tuple[list[str], list[Counters]]:
    """The phase of each match, and the season counters after 0, 1, 2... matches."""
    division, banked, earned, promotions, relegations = 6, 0, 0, 0, 0
    phase, wins, losses = LEAGUE, 0, 0
    phases, counters = [], [Counters(0, 0, 0, 6)]
    for letter in text:
        phases.append(phase)
        if phase == PROMOTION:
            wins, losses = wins + (letter == "W"), losses + (letter == "L")
            if wins == (1 if division == 6 else 2):
                banked, earned = banked + earned, 0
                promotions, division, phase, losses = promotions + 1, division - 1, LEAGUE, 0
            elif losses == 3:
                earned, phase, losses = earned - 1, LEAGUE, 0
        elif phase == RELEGATION:
            if letter == "L":
                banked, earned = banked + earned, 0
                relegations, division = relegations + 1, division + 1
            if letter != "D":
                phase, losses = LEAGUE, 0
        else:
            threshold = {6: 7, 5: 9, 4: 12, 3: 16, 2: 20, 1: 10_000}[division]
            earned = min(threshold, earned + {"W": 3, "D": 1, "L": 0}[letter])
            losses += letter == "L"
            if earned == threshold:
                phase, wins, losses = PROMOTION, 0, 0
            elif losses == 3 and division < 6:
                phase = RELEGATION
        counters.append(Counters(banked + earned, promotions, relegations, division))
    return phases, counters


def phases_of(chain: Chain) -> list[tuple[str, ...]]:
    return [inference.phases for inference in infer(chain)]


def test_full_season_identifies_the_promotion_match():
    # 3 + 1 + 3 reaches 7 points. The next win promotes, and the one after is league again.
    chain = Chain(results("WDWLWW"), {6: Counters(10, 1, 0, 5)}, season_start=True)
    assert phases_of(chain) == [(LEAGUE,)] * 3 + [(PROMOTION,)] * 2 + [(LEAGUE,)]
    assert [i.outcomes for i in infer(chain)][4] == (PROMOTED,)


def test_later_evidence_settles_an_earlier_match():
    before, after = Counters(20, 1, 0, 5), Counters(20, 2, 0, 4)
    assert phases_of(Chain(["win"], {0: before})) == [PHASES]
    # Promoted without points: the match was played in the promotion phase.
    assert phases_of(Chain(["win"], {0: before, 1: after})) == [(PROMOTION,)]


def test_a_loss_alone_proves_nothing():
    same = Counters(20, 1, 0, 5)
    assert phases_of(Chain(["loss"], {0: same, 1: same})) == [PHASES]


@pytest.mark.parametrize("division", [2, 3])
def test_unobserved_divisions_do_not_borrow_lower_division_rules(division):
    before = Counters(40, 6 - division, 0, division)
    after = Counters(40, 7 - division, 0, division - 1)
    [conclusion] = infer(Chain(["win"], {0: before, 1: after}))
    assert conclusion.phases == PHASES and len(conclusion.outcomes) > 1


def test_unknown_division_stays_unconstrained_until_a_supported_reading():
    chain = Chain(
        results("LDW"),
        {0: Counters(40, 3, 0, 3), 2: Counters(40, 3, 1, 4), 3: Counters(43, 3, 1, 4)},
    )
    first, second, third = infer(chain)
    for match in (first, second):
        assert match.phases == PHASES and len(match.outcomes) > 1
    assert third.outcomes == ("no_change",)


def test_promotion_attempt_does_not_inherit_league_losses():
    # In this model only the three losses after reaching the threshold end the attempt.
    chain = Chain(results("LLWWWLLL"), season_start=True)
    assert [i.outcomes for i in infer(chain)[-3:]] == [
        ("no_change",),
        ("no_change",),
        ("attempt_failed",),
    ]


def test_ordinary_points_mean_a_league_match_and_relegation_is_recognized():
    before = Counters(20, 1, 0, 5)
    assert phases_of(Chain(["draw"], {0: before, 1: Counters(21, 1, 0, 5)})) != [PHASES]
    relegated = infer(Chain(["loss"], {0: before, 1: Counters(20, 1, 1, 6)}))[0]
    assert (relegated.phases, relegated.outcomes) == ((RELEGATION,), (RELEGATED,))


def test_an_observed_phase_narrows_the_neighbors():
    same = Counters(20, 1, 0, 5)
    chain = Chain(results("LLW"), {0: same, 3: Counters(20, 2, 0, 4)}, {0: PROMOTION})
    assert phases_of(chain)[0] == (PROMOTION,)
    assert phases_of(chain)[2] == (PROMOTION,)


def test_impossible_counters_are_reported_not_explained():
    chain = Chain(results("WW"), {0: Counters(5, 0, 0, 6), 1: Counters(50, 0, 0, 6)})
    first, second = infer(chain)
    assert first.contradiction
    assert not second.contradiction


def season(text: str, readings: list[int], lag: timedelta = timedelta(0)):
    """Matches six hours apart, and settled counters after the given numbers of matches."""
    _, counters = simulate(text)
    matches = [
        LeagueMatch(i, START + timedelta(hours=6 * i), r) for i, r in enumerate(results(text))
    ]
    return matches, [reading(text, counters, n, n) for n in readings]


def reading(text, counters, games: int, played: int, hours_after: float = 5) -> Reading:
    """Counters that include `games` matches, last seen when `played` had been played."""
    done = text[:games]
    record = (done.count("W"), done.count("D"), done.count("L"))
    seen = START + timedelta(hours=6 * (played - 1) + hours_after)
    return Reading(100 + games, seen, record, counters[games])


def inferred(matches, readings, **evidence) -> dict[int, tuple[str, ...]]:
    return {
        match.id: inference.phases
        for segment in build_segments(matches, readings, **evidence)
        for match, inference in zip(segment.matches, infer(segment.chain), strict=True)
    }


def test_complete_archive_starts_at_the_first_match_of_the_season():
    matches, readings = season("WDWLW", [5])
    assert inferred(matches, readings)[3] == (PROMOTION,)
    # With the first match missing, the start is unknown and so are the phases.
    assert inferred(matches[1:], readings)[3] == PHASES


def test_delayed_counters_are_not_mistaken_for_current_ones():
    text = "WDWLW"
    matches, _ = season(text, [])
    _, counters = simulate(text)
    # EA had listed five matches, but its counters still covered four.
    delayed = reading(text, counters, games=4, played=5, hours_after=0.1)
    assert all(len(s.chain.counters) == 0 for s in build_segments(matches, [delayed]))
    final = reading(text, counters, 5, 5)
    (segment,) = build_segments(matches, [delayed, final])
    assert segment.chain.counters == {4: counters[4], 5: counters[5]}


def test_a_missing_match_cuts_the_timeline():
    matches, readings = season("WDWLWWW", [2, 6, 7])
    del matches[3]
    segments = build_segments(matches, readings)
    assert not any(len(s.matches) > 2 for s in segments)
    assert [m.id for s in segments for m in s.matches] == [0, 1, 2, 4, 5, 6]


def test_recorded_gaps_cut_the_timeline():
    matches, readings = season("WDWLW", [5])
    gap = (matches[1].played_at, matches[2].played_at)
    segments = build_segments(matches, readings, gaps=[gap])
    assert [len(s.matches) for s in segments] == [2, 3]
    # Even a hole right next to a stored match, as from a rejected payload.
    hole = matches[2].played_at
    assert len(build_segments(matches, readings, gaps=[(hole, hole)])) > 1


def test_equal_match_times_cannot_establish_order():
    matches, readings = season("WDWLW", [5])
    matches[3] = LeagueMatch(3, matches[2].played_at, matches[3].result)
    assert inferred(matches, readings)[3] == PHASES


def test_future_game_cannot_be_placed_in_earlier_snapshot():
    matches, final = season("WDWLW", [5])
    too_early = reading("WDWLW", simulate("WDWLW")[1], 4, 2, hours_after=0.1)
    (segment,) = build_segments(matches, [too_early, *final])
    assert set(segment.snapshots) == {5}


def test_a_new_season_is_separate():
    matches, readings = season("WDWLW", [5])
    reset = Reading(200, START + timedelta(hours=40), (0, 0, 0), Counters(0, 0, 0, 6))
    later = LeagueMatch(9, START + timedelta(hours=50), "win")
    segments = build_segments([*matches, later], [*readings, reset])
    assert [len(s.matches) for s in segments] == [5, 1]


def test_delayed_empty_counters_are_not_a_new_season():
    matches, readings = season("WDWLW", [5])
    delayed = reading("WDWLW", simulate("WDWLW")[1], games=0, played=1, hours_after=0.1)
    (segment,) = build_segments(matches, [delayed, *readings])
    assert segment.chain.season_start


@pytest.mark.parametrize("complete", [True, False], ids=["complete", "with_missing_matches"])
def test_the_true_phase_is_never_ruled_out(complete):
    rng = random.Random(7)
    settled = 0
    for _ in range(400):
        text = "".join(rng.choices("WDL", (5, 2, 4), k=rng.randint(3, 30)))
        truth, counters = simulate(text)
        matches, _ = season(text, [])
        readings = []
        for played in range(1, len(text) + 1):
            if rng.random() < 0.3:
                readings.append(reading(text, counters, played - 1, played, hours_after=0.1))
            if rng.random() < 0.5:
                readings.append(reading(text, counters, played, played))
        if not complete:
            matches = [match for match in matches if rng.random() < 0.9]
        elif rng.random() < 0.5:
            matches = matches[rng.randint(0, len(matches) - 1) :]  # Tracking began later.
        for match_id, phases in inferred(matches, readings).items():
            assert truth[match_id] in phases, (text, match_id)
            settled += len(phases) == 1
    assert settled > 500  # Caution must not make the inference useless.
