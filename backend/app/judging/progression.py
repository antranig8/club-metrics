"""Infer which phase of its division a club was in before each league match.

EA labels league, promotion and relegation matches alike, but its season counters behave
differently in each phase. docs/phase-2.md records how these rules were derived and tested:

- League matches add 3 or 1 points, up to the division's promotion threshold.
- At the threshold the promotion phase begins and points stop. Wins promote the club. Too many
  losses end the attempt and cost points.
- After repeated losses a relegation phase can begin, in which a loss relegates the club.
  This part rests on few observations, so it stays a possibility until relegation happens.

The filter keeps every history that fits the counters. One surviving phase is an inference;
several are reported as ambiguous. It never guesses.
"""

from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

LEAGUE, PROMOTION, RELEGATION = PHASES = ("league", "promotion", "relegation")
PROMOTED, RELEGATED, ATTEMPT_FAILED, NONE = "promoted", "relegated", "attempt_failed", "no_change"

BOTTOM_DIVISION = 6
TOP_DIVISION = 1
# Points at which the promotion phase began. Higher divisions were not observed.
PROMOTION_THRESHOLD = {6: 7, 5: 9, 4: 12}
LOSSES_BEFORE_RELEGATION_PHASE = 3
# Observed pattern, distinct from league losses. This is not an eligibility rule.
ATTEMPT_LOSSES = 3
GAIN = {"win": 3, "draw": 1, "loss": 0}


@dataclass(frozen=True)
class Counters:
    """EA's season totals after a known number of matches."""

    points: int
    promotions: int
    relegations: int
    division: int


@dataclass(frozen=True)
class _State:
    phase: str
    losses: int = 0  # Losses within the current phase only.
    earned: int | None = None  # Points since entering the division, if known.
    division: int | None = None
    # Changes since the last counters. None matches anything.
    points: int | None = None
    promotions: int | None = None
    relegations: int | None = None


@dataclass
class Chain:
    """Consecutive league matches with no known gap, and what was observed around them.
    Positions count matches already played: position 0 is before the first."""

    results: list[str | None]
    counters: dict[int, Counters] = field(default_factory=dict)
    observed_phases: dict[int, str] = field(default_factory=dict)
    season_start: bool = False


@dataclass(frozen=True)
class Inference:
    phases: tuple[str, ...]  # Possible phases before the match.
    outcomes: tuple[str, ...]  # Possible effects of the match.
    contradiction: bool = False  # The evidence fits no known rule.


def infer(chain: Chain) -> list[Inference]:
    """One inference per match. Evidence from later matches also narrows earlier ones."""
    if chain.season_start:
        states = {_State(LEAGUE, 0, 0, BOTTOM_DIVISION, 0, 0, 0)}
        previous = Counters(0, 0, 0, BOTTOM_DIVISION)
    else:
        states, previous = set(_anywhere(None)), None
    states, previous, _ = _observe(states, previous, chain, 0)

    inferences: list[Inference] = []
    # Transitions of the matches since the last contradiction: (before, outcome, after).
    steps: list[set[tuple[_State, str, _State]]] = []
    for position, result in enumerate(chain.results, start=1):
        step = {
            (before, outcome, after)
            for before in states
            for outcome, after in _play(before, result)
        }
        reached, previous, relabel = _observe({s[2] for s in step}, previous, chain, position)
        steps.append(
            {(b, outcome, relabel[after]) for b, outcome, after in step if after in relabel}
        )
        if not reached:
            inferences += [Inference(PHASES, (), contradiction=True)] * len(steps)
            steps = []
            reached = set(_anywhere(previous.division if previous else None))
        states = reached
    return inferences + _trace_back(steps)


def _trace_back(steps: list[set[tuple[_State, str, _State]]]) -> list[Inference]:
    """Drop transitions that lead nowhere, then summarize what is left."""
    inferences: list[Inference] = []
    alive: set[_State] | None = None
    for step in reversed(steps):
        kept = {t for t in step if alive is None or t[2] in alive}
        alive = {before for before, _, _ in kept}
        inferences.append(
            Inference(
                tuple(p for p in PHASES if any(before.phase == p for before in alive)),
                tuple(sorted({outcome for _, outcome, _ in kept})),
            )
        )
    return inferences[::-1]


def _observe(
    states: set[_State], previous: Counters | None, chain: Chain, position: int
) -> tuple[set[_State], Counters | None, dict[_State, _State]]:
    """Keep the states that agree with what was seen at this position."""
    phase = chain.observed_phases.get(position)
    kept = [s for s in states if phase is None or s.phase == phase]
    counters = chain.counters.get(position)
    if counters is None:
        relabel = {s: s for s in kept}
        return set(kept), previous, relabel

    relabel = {}
    for s in kept:
        if s.division not in (None, counters.division):
            continue
        if s.phase == RELEGATION and counters.division == BOTTOM_DIVISION:
            continue
        if previous is not None and not (
            s.points in (None, counters.points - previous.points)
            and s.promotions in (None, counters.promotions - previous.promotions)
            and s.relegations in (None, counters.relegations - previous.relegations)
        ):
            continue
        relabel[s] = _State(s.phase, s.losses, s.earned, counters.division, 0, 0, 0)
    return set(relabel.values()), counters, relabel


def _anywhere(division: int | None) -> Iterator[_State]:
    delta = None if division is None else 0
    for losses in range(LOSSES_BEFORE_RELEGATION_PHASE + 1):
        yield _State(LEAGUE, losses, None, division, delta, delta, delta)
    # Joining mid-attempt does not establish how many losses already occurred.
    for losses in range(ATTEMPT_LOSSES):
        yield _State(PROMOTION, losses, None, division, delta, delta, delta)
    if division != BOTTOM_DIVISION:
        yield _State(RELEGATION, 0, None, division, delta, delta, delta)


def _play(state: _State, result: str | None) -> Iterable[tuple[str, _State]]:
    if result is None or (state.division is not None and state.division not in PROMOTION_THRESHOLD):
        # No evidence describes these cases, so anything may follow.
        unknown = [_State(s.phase, s.losses) for s in _anywhere(None)]
        return [(o, s) for s in unknown for o in (NONE, PROMOTED, RELEGATED, ATTEMPT_FAILED)]
    return list(
        {LEAGUE: _league, PROMOTION: _promotion, RELEGATION: _relegation}[state.phase](
            state, result
        )
    )


def _league(state: _State, result: str) -> Iterator[tuple[str, _State]]:
    if result == "loss":
        losses = min(state.losses + 1, LOSSES_BEFORE_RELEGATION_PHASE)
        yield NONE, _move(state, LEAGUE, losses=losses)
        if losses == LOSSES_BEFORE_RELEGATION_PHASE and state.division != BOTTOM_DIVISION:
            yield NONE, _move(state, RELEGATION)
        return
    gain, threshold = GAIN[result], PROMOTION_THRESHOLD.get(state.division)
    if state.earned is not None and threshold is not None:
        earned = min(threshold, state.earned + gain)
        phase = PROMOTION if earned == threshold else LEAGUE
        losses = 0 if phase == PROMOTION else state.losses
        yield NONE, _move(state, phase, points=earned - state.earned, losses=losses)
        return
    yield NONE, _move(state, LEAGUE, points=gain, losses=state.losses)
    for points in range(1, gain + 1):
        yield NONE, _move(state, PROMOTION, points=points)


def _promotion(state: _State, result: str) -> Iterator[tuple[str, _State]]:
    if result == "win":
        yield (
            PROMOTED,
            _State(
                LEAGUE,
                0,
                0,
                None if state.division is None else state.division - 1,
                state.points,
                _add(state.promotions, 1),
                state.relegations,
            ),
        )
        if state.division != BOTTOM_DIVISION:  # Division 5 took two wins.
            yield NONE, state
        return
    if result != "loss":
        yield NONE, state
        return
    if state.losses + 1 < ATTEMPT_LOSSES:
        yield NONE, _move(state, PROMOTION, losses=state.losses + 1)
        return
    penalties = (1,) if state.division == BOTTOM_DIVISION else (1, 2, 3)
    for penalty in penalties:
        for losses in range(LOSSES_BEFORE_RELEGATION_PHASE + 1):
            yield ATTEMPT_FAILED, _move(state, LEAGUE, points=-penalty, losses=losses)


def _relegation(state: _State, result: str) -> Iterator[tuple[str, _State]]:
    if result == "loss":
        yield (
            RELEGATED,
            _State(
                LEAGUE,
                0,
                None,
                None if state.division is None else state.division + 1,
                None,
                state.promotions,
                _add(state.relegations, 1),
            ),
        )
        yield NONE, state
        return
    # How a club survives was not established, nor whether these matches earn points.
    for points in (0, GAIN[result]):
        yield NONE, _move(state, RELEGATION, points=points)
        for losses in range(LOSSES_BEFORE_RELEGATION_PHASE + 1):
            yield NONE, _move(state, LEAGUE, points=points, losses=losses)


def _move(state: _State, phase: str, *, points: int = 0, losses: int = 0) -> _State:
    return _State(
        phase,
        losses,
        _add(state.earned, points),
        state.division,
        _add(state.points, points),
        state.promotions,
        state.relegations,
    )


def _add(value: int | None, change: int) -> int | None:
    return None if value is None else value + change
