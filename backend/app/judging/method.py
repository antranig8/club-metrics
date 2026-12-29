"""The candidate judging procedure on synthetic input only (Phase 3C). It judges no real player.

Pure functions: no database, collector, clock, file or random numbers. Every undecided number
is a required setting without a default, and no setting can be marked approved. The binding
decisions and open questions are in docs/judging-methodology.md, the choices made here and
their weaknesses in docs/phase-3c.md.

The target is what each person actually did in the window, not how good they are. Merit comes
first and names the leader. Evidence can then only withhold the award, never pass it on.
"""

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from math import fsum, hypot, inf, sqrt
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StrictBool, model_validator

NOTICE = "Synthetic experiment. No rule or number is approved. It names no award winner."
METHOD_VERSION = "synthetic-3c-v5"

# Real identifiers never look like this, so real evidence is refused without an adapter.
Synthetic = Annotated[str, Field(pattern=r"^synthetic-.+")]
# One spelling per statistic, so that a second spelling cannot pass as a second statistic.
Statistic = Annotated[str, Field(pattern=r"^[a-z]+(_[a-z]+)*$")]
Number = Annotated[float, Field(allow_inf_nan=False)]
Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Limit = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Fraction = Annotated[float, Field(ge=0, le=1)]
Part = Annotated[float, Field(gt=0, le=1)]
# Who a person controlled: their own pro all match, other characters as well (ANY), or unknown.
Controller = Literal["own", "any", "unknown"]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, revalidate_instances="always")


# Rules.


# Decision 18a. Domains describe the work. A role expects more of some and excludes none.
Domain = Literal[
    "finishing",
    "creation",
    "progression",
    "possession",
    "defending",
    "goalkeeping",
    "off_ball",
]
# Decision 18b. EA's own verdicts are descriptive and can never be a component.
VERDICT = re.compile(r"rating|motm|manofthematch|^mom$")


class Component(_Model):
    """One statistic a role is judged on, against others who played that role."""

    domain: Domain
    family: str  # Statistics in one family count some of the same actions.
    weight: Number  # Negative for mistakes.
    expected: Number  # Per full match.
    spread: Positive  # Between full matches.
    # Decision 14. Only a validated statistic earns merit. Any other is a gap in every match.
    reliability: Literal["validated", "provisional", "disputed", "unavailable"]
    # Who was controlled when personal attribution was confirmed. Elsewhere it is a gap too.
    confirmed_for: frozenset[Literal["own", "any"]]

    @model_validator(mode="after")
    def _check(self) -> "Component":
        if not self.weight:
            raise ValueError("a component without weight credits nothing")
        return self

    def credits(self, controller: Controller) -> bool:
        if self.reliability != "validated":
            return False
        return controller in self.confirmed_for or (
            controller == "unknown" and len(self.confirmed_for) == 2
        )


class Role(_Model):
    """What a role is judged on, from a reference group that contains nobody being judged."""

    components: dict[Statistic, Component] = Field(min_length=1)
    spread: Positive  # Of the weighted average of the components, between full matches.
    # Decision 16. Standard errors of the reference: of the expectation, in role spreads, and of
    # the spread, as a fraction of it. None if no independent reference supports the role.
    error: Limit | None
    spread_error: Limit
    reference: frozenset[Synthetic]  # Club members whose earlier evidence is part of it.

    @model_validator(mode="after")
    def _check(self) -> "Role":
        if max(Counter(c.family for c in self.components.values()).values()) > 1:
            raise ValueError("at most one component from each family")
        named = {n for name, c in self.components.items() for n in (name, c.family)}
        if any(VERDICT.search(re.sub("[^a-z]", "", n.lower())) for n in named):
            raise ValueError("EA's rating and man of the match earn no merit")
        return self


class Rules(_Model):
    """Every open number. Nothing has a default, and nothing here can be approved."""

    name: str = Field(min_length=1)
    status: Literal["experimental"]
    roles: dict[str, Role] = Field(min_length=1)
    match_cap: Positive  # One result per match stays within this many role spreads.
    # Decision 20: weight of the most important match against an ordinary one, and its limit.
    decisive_weight: Annotated[float, Field(ge=1, allow_inf_nan=False)]
    context_limit: Limit
    cover_limit: Limit  # Decision 8a.
    achievement_limit: Limit  # Decision 8b.
    shared_limit: Limit  # Decision 21: for context, cover and achievement together.
    # Decision 22: what an unreadable component might have been, in component spreads. A match
    # of which nothing is readable could have been anything up to the cap.
    gap_low: Number
    gap_high: Number
    # Decision 17: the least part of the time plausibly spent on the own pro by whoever also
    # controlled others. It widens the range in both directions and never moves merit.
    own_pro_low: Part
    # How far work that nothing measures might move anyone's merit, by name. Never empty.
    unmeasured: dict[str, Positive] = Field(min_length=1)
    # Decision 15. The least evidence that can win: the equivalent of so many independent full
    # matches, given how alike matches of one session are, and the least readable part of the role.
    session_share: Fraction
    least_information: Positive
    least_coverage: Part
    # Decision 23. Standard errors of one match result as a record of what was really done: its
    # own, and one shared by a session. A lead must exceed `margin` of the combined errors.
    match_error: Limit
    session_error: Limit
    margin: Positive

    @model_validator(mode="after")
    def _check(self) -> "Rules":
        if self.gap_low >= self.gap_high:
            raise ValueError("gap_low must be below gap_high")
        return self


# Evidence.


class Reading(_Model):
    """A count and its state. Only a measured reading has a value, and zero is a value."""

    state: Literal["measured", "missing", "invalid", "disputed", "not_applicable"]
    value: Number | None = None

    @model_validator(mode="after")
    def _check(self) -> "Reading":
        if (self.state == "measured") != (self.value is not None):
            raise ValueError("a measured reading needs a value and no other state has one")
        return self


class Extra(_Model):
    """Successful cover that met a club need, or a contribution to a collective success."""

    kind: Literal["cover", "achievement"]
    # The recorded action behind it, by its number in the match. One action, one person, one
    # credit, however it is described.
    event: Annotated[int, Field(ge=0)]
    counted_in: Statistic | None  # The statistic that already counts this action, if any.
    quality: Fraction | None  # None if it is claimed without evidence.
    doubt: Fraction  # How far the quality may be off, either way.


class Appearance(_Model):
    """What is known of one person's own pro in one match."""

    player: Synthetic
    match: Synthetic
    session: Synthetic  # Matches played together share more than chance.
    order: int  # Kickoff order inside the window.
    role: str | None  # The role actually played. None if unknown.
    share: Part | None  # Of the match. None if time was lost.
    controller: Controller
    readings: dict[Statistic, Reading]  # The own pro only. One left out is missing, never zero.
    other_characters: dict[str, Number] = {}  # Decision 11: research only, never read below.
    importance: Fraction | None = None  # Stakes and opponent, from ordinary to most important.
    recorded_before_kickoff: bool = False
    extras: tuple[Extra, ...] = ()
    revision: int = 0  # A correction has a higher number and replaces the earlier reading.

    @property
    def stakes(self) -> float | None:
        return self.importance if self.recorded_before_kickoff else None


class _Declaration(_Model):
    """What the caller vouches for. It is part of the input and of its fingerprint."""

    window: Annotated[str, Field(min_length=1)]
    complete: StrictBool  # Text such as "false" would otherwise count as a yes.


# Results.


@dataclass(frozen=True)
class Exposure:
    """Least and most that one role may make up of someone's window, however gaps are filled."""

    share: tuple[float, float]  # Of the average.
    credit: tuple[float, float]  # Of the performance.


# Decision 15. Provisional has readable merit and too little behind it. The last has no merit.
Standing = Literal["qualified", "provisional", "insufficient evidence"]


@dataclass(frozen=True)
class Assessment:
    """Merit and evidence stay apart. Neither is computed from the other."""

    merit: float | None  # From readable evidence. None if there is none.
    parts: dict[str, float]  # performance, context, cover, achievement, limited
    domains: dict[str, float]  # Where the performance comes from, before the match cap.
    # Average result in the first, middle and last third of the time played. It shows whether
    # quality was sustained and moves nothing.
    course: tuple[float, float, float] | None
    low: float  # With every gap at its plausible worst.
    high: float  # With every gap at its plausible best.
    error: float  # Standard error of the average as a record of what was done.
    standing: Standing  # Decision 15. It adds and removes no merit.
    shortfalls: tuple[str, ...]  # Why someone is not qualified.
    information: float  # In independent full matches.
    coverage: float  # Readable part of the role's weight, over all time played.
    appearances: int
    sessions: int
    equivalent_matches: float
    by_role: dict[str, tuple[float, float]]  # Share of the time read, and of the performance.
    exposure: dict[str, Exposure]  # Every role played or possibly played, read or not.
    unread_roles: tuple[str, ...]  # Played, and nothing in them can be read. Coverage may hide it.
    states: dict[str, int]  # Readings by state, with true zeros counted separately.
    gaps: dict[str, int]
    roles: dict[str, int]
    uncredited: dict[str, int]  # Recorded statistics that earn nothing in the role played.
    other_characters: dict[str, float]  # Kept for research.


@dataclass(frozen=True)
class Lead:
    """The leader against one rival."""

    shown: float | None  # In observed merit. None if the rival's cannot be read.
    worst: float  # With every gap and all unmeasured work against the leader.
    needed: float  # The margin for errors in the record and in the role references.


Outcome = Literal["confirmed", "provisional", "undetermined"]  # Decision 24.


@dataclass(frozen=True)
class Verdict:
    """How one set of rules ends. Confirmed means distinguished, not awarded."""

    outcome: Outcome
    leaders: tuple[str, ...]  # Highest observed merit among everyone, qualified or not.
    reason: str
    leads: dict[str, Lead]


@dataclass(frozen=True)
class Decision(Verdict):
    """The primary verdict after every alternative had its chance to weaken it."""

    window: str
    complete: bool  # As declared. Nobody here has checked it.
    on_performance_alone: tuple[str, ...]  # Who would lead without any secondary influence.
    unmeasured: dict[str, float]  # Named beside every result (decision 2).
    alternatives: dict[str, Verdict]
    players: dict[str, Assessment]
    superseded: int  # Earlier revisions, kept by the caller.
    rules_fingerprint: str
    input_fingerprint: str
    method_version: str = METHOD_VERSION
    notice: str = NOTICE


def resolve(
    evidence: Iterable[Appearance],
    rules: Rules,
    alternatives: Sequence[Rules],
    *,
    window: str,
    complete: bool,
) -> Decision:
    """One preselected synthetic window. Alternatives can only weaken the primary result.

    `complete` states that every match of the window is present. A match known to be lost needs
    an empty appearance, in its place in the order, for everyone who may have played, with any
    cover or achievement that may have been part of it as a claim. Matches that may be missing
    without a trace cannot be tested, so nothing is then confirmed.

    Callers retain source revisions, admission records and settings for reproduction.
    This experiment has no club, calendar, category, control or real-match input path.
    """
    declared = _Declaration(window=window, complete=complete)
    # Copies, constructed instances and edits inside frozen dictionaries bypass validation.
    rules = Rules.model_validate(rules)
    alternatives = tuple(Rules.model_validate(v) for v in alternatives)
    current, superseded = _current(Appearance.model_validate(a) for a in evidence)
    verdict, others, players = judge(current, rules, alternatives, complete=declared.complete)
    return Decision(
        **vars(verdict),
        window=declared.window,
        complete=declared.complete,
        on_performance_alone=_highest(
            {p: a.parts["performance"] for p, a in players.items() if a.merit is not None}
        ),
        unmeasured=dict(rules.unmeasured),
        alternatives=others,
        players=players,
        superseded=superseded,
        rules_fingerprint=_fingerprint([rules, *alternatives]),
        input_fingerprint=_fingerprint(
            [declared, *sorted(current, key=lambda a: (a.player, a.match))]
        ),
    )


def judge(
    current: Iterable[Appearance],
    rules: Rules,
    alternatives: Sequence[Rules] = (),
    *,
    complete: bool = True,
) -> tuple[Verdict, dict[str, Verdict], dict[str, Assessment]]:
    """Steps 4 to 12 for inputs that `resolve` or a generator has already checked."""
    windows: dict[str, list[Appearance]] = defaultdict(list)
    for appearance in current:
        windows[appearance.player].append(appearance)
    for window in windows.values():
        window.sort(key=lambda a: (a.order, a.match))
    players = _assess(windows, rules)
    verdict = _verdict(players, rules, complete)
    others = {
        f"{number}: {variant.name}": _verdict(_assess(windows, variant), variant, complete)
        for number, variant in enumerate(alternatives, 1)
    }
    outcome, reason = verdict.outcome, verdict.reason
    for other in others.values():
        if outcome == "undetermined":
            break
        if other.leaders != verdict.leaders:
            outcome, reason = "undetermined", "an alternative changes the leader"
        elif other.outcome == "undetermined":
            outcome, reason = "undetermined", f"under an alternative, {other.reason}"
        elif other.outcome == "provisional" and outcome == "confirmed":
            outcome, reason = "provisional", f"under an alternative, {other.reason}"
    return Verdict(outcome, verdict.leaders, reason, verdict.leads), others, players


class Override(_Model):
    """The owner's own choice of outcome (decision 26). It certifies nothing."""

    selected: Synthetic | None  # None withholds the award.
    decided_at: AwareDatetime
    owner_is_contender: bool  # Disclosed with the outcome.
    reason: str | None = None


@dataclass(frozen=True)
class Official:
    """What would be announced, beside every analysis that preceded it."""

    analyses: tuple[Decision, ...]  # The original first, then re-evaluations of new evidence.
    override: Override | None

    @property
    def basis(self) -> Literal["analysis", "owner override", "deferred"]:
        if self.override:
            return "owner override"
        return "analysis" if self.analyses[-1].outcome == "confirmed" else "deferred"

    @property
    def selected(self) -> str | None:
        if self.override:
            return self.override.selected
        return self.analyses[-1].leaders[0] if self.basis == "analysis" else None


def record(analyses: Sequence[Decision], override: Override | None = None) -> Official:
    """New evidence is judged by the same frozen rules. An override changes no analysis."""
    if not analyses:
        raise ValueError("an outcome needs its analysis, even if the owner overrides it")
    if len({(d.rules_fingerprint, d.method_version, d.window) for d in analyses}) > 1:
        raise ValueError("a re-evaluation must use the original rules and window")
    if override:
        override = Override.model_validate(override)
        if override.selected and override.selected not in analyses[-1].players:
            raise ValueError("the selected player is not in the analysis")
    return Official(tuple(analyses), override)


def _dump(model: BaseModel) -> str:
    return json.dumps(model.model_dump(), sort_keys=True, default=sorted)  # Sets have no order.


def _fingerprint(models: Iterable[BaseModel]) -> str:
    return hashlib.sha256("\n".join(map(_dump, models)).encode()).hexdigest()


def _current(evidence: Iterable[Appearance]) -> tuple[list[Appearance], int]:
    """One appearance per person and match, and how many earlier revisions it replaced.

    Copies add nothing, and conflicts are refused.
    """
    latest: dict[tuple[str, str], Appearance] = {}
    sessions: dict[str, tuple[str, int]] = {}
    orders: dict[tuple[str, int], str] = {}
    stakes: dict[str, float] = {}
    revisions: dict[tuple[str, str, int], Appearance] = {}
    for a in evidence:
        if revisions.setdefault((a.player, a.match, a.revision), a) != a:
            raise ValueError("one revision of an appearance has two versions")
        key = (a.player, a.match)
        if key not in latest or a.revision > latest[key].revision:
            latest[key] = a
    for a in latest.values():
        if sessions.setdefault(a.match, (a.session, a.order)) != (a.session, a.order):
            raise ValueError("one match has two sessions or two places in the order")
        if orders.setdefault((a.player, a.order), a.match) != a.match:
            raise ValueError("ambiguous match order for one player")
        if a.stakes is not None and stakes.setdefault(a.match, a.stakes) != a.stakes:
            raise ValueError("conflicting pre-match stakes")
    events = [(a.match, extra.event) for a in latest.values() for extra in a.extras]
    if len(events) > len(set(events)):
        raise ValueError("one action is credited twice")
    return list(latest.values()), len(revisions) - len(latest)


# Steps 4 to 6: one result per match.


def _clip(value: float, limit: float) -> float:
    return max(-limit, min(limit, value))


def _terms(
    a: Appearance, role: Role, gap: float | None = None, own: float = 1.0, pick=max
) -> list[tuple[str, float, float]]:
    """Domain, credit and weight of each component, against expectations for the time played.

    `gap` stands in for unreadable components. Without it they are left out, which keeps the
    level of the others. `own` is the least part of the time spent on the own pro. Each count
    may come from all of the time or from that part, whichever `pick` prefers.
    """
    found = []
    times = [] if a.share is None else [a.share] if own == 1 else [a.share, a.share * own]
    for name, c in role.components.items():
        reading = a.readings.get(name) or Reading(state="missing")
        if reading.state == "not_applicable":
            continue
        if times and reading.value is not None and c.credits(a.controller):
            # Compare with expected production over the same exposure. The window
            # weights the standardized rate by actual time, including for early exits.
            credits = [c.weight * (reading.value - c.expected * t) / (c.spread * t) for t in times]
            found.append((c.domain, pick(credits), abs(c.weight)))
        elif gap is not None:
            found.append((c.domain, abs(c.weight) * gap, abs(c.weight)))
    return found


def _match_result(terms: list[tuple[str, float, float]], role: Role, cap: float) -> float | None:
    """One capped result, never projected to more time. None if nothing could be judged."""
    if not terms:
        return None
    return _clip(fsum(t for _, t, _ in terms) / fsum(w for *_, w in terms) / role.spread, cap)


def _bound(a: Appearance, rules: Rules, gap: float, pick) -> float | None:
    """The plausible worst or best match. An unknown role could have been any of them."""
    roles = [r for name, r in rules.roles.items() if a.role in (None, name)]
    if roles and not any(r.components.keys() - _inapplicable(a) for r in roles):
        return None  # Nothing in this match was there to be judged.
    if not any(_terms(a, r) for r in roles):
        return pick(-rules.match_cap, rules.match_cap)
    own = 1.0 if a.controller == "own" else rules.own_pro_low
    found = [_match_result(_terms(a, r, gap, own, pick), r, rules.match_cap) for r in roles]
    return pick(x for x in found if x is not None)


def _inapplicable(a: Appearance) -> set[str]:
    return {name for name, r in a.readings.items() if r.state == "not_applicable"}


# Steps 7 to 9: one merit per window.


@dataclass(frozen=True)
class _Result:
    source: Appearance
    value: float
    time: float

    def weight(self, rules: Rules, unknown: float = 0.0) -> float:
        stakes = unknown if self.source.stakes is None else self.source.stakes
        return self.time * (1 + (rules.decisive_weight - 1) * stakes)


def _mean(values: Iterable[float], weights: Iterable[float]) -> float:
    pairs = list(zip(values, weights, strict=True))
    return fsum(v * w for v, w in pairs) / fsum(w for _, w in pairs)


def _merit(
    extras: dict[str, float], rules: Rules, weighted: float, plain: float
) -> tuple[float, dict[str, float]]:
    parts = {
        "performance": plain,
        "context": _clip(weighted - plain, rules.context_limit),
        "cover": rules.cover_limit * extras["cover"],
        "achievement": rules.achievement_limit * extras["achievement"],
    }
    wanted = fsum(parts[name] for name in ("context", "cover", "achievement"))
    parts["limited"] = _clip(wanted, rules.shared_limit) - wanted
    return fsum(parts.values()), parts


def _contexts(rules: Rules) -> tuple[bool, ...]:
    """Whether merit can follow the plain average, or also the one weighted by stakes. Limits
    decide which, person by person, so errors are taken for both and the larger one counts."""
    weighted = rules.decisive_weight > 1 and rules.context_limit and rules.shared_limit
    return (False, True) if weighted else (False,)


def _extreme_mean(results: list[_Result], rules: Rules, pick, *, context: bool) -> float:
    """Bound a mean over unknown time and stakes, allowing each lost duration to vary.

    Start at minimum exposure. Increasing a weight helps exactly when its value is on
    the helpful side of the current mean, so examine prefixes in that order.
    """
    base, optional = [], []
    for r in results:
        low = r.weight(rules) if context else r.time
        high = r.weight(rules, 1.0) if context else r.time
        if r.source.share is None:
            low, high = 0.0, rules.decisive_weight if context else 1.0
        base.append((r.value, low))
        if high > low:
            optional.append((r.value, high - low))
    numerator = fsum(v * w for v, w in base)
    total = fsum(w for _, w in base)
    found = [numerator / total] if total else []
    for value, extra in sorted(optional, reverse=pick is max):
        numerator += value * extra
        total += extra
        found.append(numerator / total)
    return pick(found)


def _extras(window: list[Appearance], rules: Rules, pick=None) -> dict[str, float]:
    """Average quality, so more occasions alone earn nothing. Claims earn nothing either.

    An action that a credited statistic already counts is not credited again.
    """
    found = {}
    for kind in ("cover", "achievement"):
        quality = []
        for a in window:
            credited = rules.roles[a.role].components if a.role in rules.roles else {}
            for e in a.extras:
                if e.kind != kind or e.counted_in in credited:
                    continue
                if pick is None:
                    quality += [] if e.quality is None else [e.quality]
                elif e.quality is None:
                    quality.append(pick(0.0, 1.0))
                else:
                    quality.append(
                        min(1.0, max(0.0, pick(e.quality - e.doubt, e.quality + e.doubt)))
                    )
        found[kind] = fsum(quality) / len(quality) if quality else 0.0
    return found


def _readable(window: list[Appearance], rules: Rules) -> list[_Result]:
    results = []
    for a in window:
        if a.role in rules.roles and a.share is not None:
            role = rules.roles[a.role]
            value = _match_result(_terms(a, role), role, rules.match_cap)
            if value is not None:
                results.append(_Result(a, value, a.share))
    return results


def _range(window: list[Appearance], rules: Rules) -> tuple[float, float]:
    """Conservative bounds. Merit is monotone in the plain and weighted means, even
    with both limits. Their extrema may occur at different lost durations."""
    ends = []
    for gap, pick in ((rules.gap_low, min), (rules.gap_high, max)):
        results = [
            _Result(a, value, a.share or 1.0)
            for a in window
            if (value := _bound(a, rules, gap, pick)) is not None
        ]
        if not results:
            return -rules.match_cap, rules.match_cap
        plain = _extreme_mean(results, rules, pick, context=False)
        extreme = _extreme_mean(results, rules, pick, context=True)
        ends.append(_merit(_extras(window, rules, pick), rules, extreme, plain)[0])
    return ends[0], ends[1]


# Step 10: what the evidence can carry. A lost match never makes any of this look better.


def _error(window: list[Appearance], rules: Rules) -> float:
    """Of the average, as a record of what was done. How much form varied is no error.

    What is unknown weighs its most in the errors and its least in the total: lost time, and
    stakes nobody recorded before kickoff.
    """
    found = []
    for context in _contexts(rules):
        own = known = 0.0
        sessions = defaultdict(float)
        for a in window:
            r = _Result(a, 0.0, a.share or 1.0)
            most = r.weight(rules, 1.0) if context else r.time
            own += most**2 / r.time
            sessions[a.session] += most
            if a.share is not None:
                known += r.weight(rules) if context else r.time
        if not known:
            return inf
        shared = fsum(t * t for t in sessions.values())
        found.append(sqrt(rules.match_error**2 * own + rules.session_error**2 * shared) / known)
    return max(found)


def _information(results: list[_Result], rules: Rules) -> float:
    """Matches of one session are alike, so a long evening says less than it seems to.

    It uses this person's own time only. How steady the others were lends nobody certainty.
    """
    sessions = defaultdict(float)
    for r in results:
        own = 1.0 if r.source.controller == "own" else rules.own_pro_low
        sessions[r.source.session] += r.time * own
    alike = rules.session_share
    return fsum(1 / (alike + (1 - alike) / t) for t in sessions.values())


def _coverage(window: list[Appearance], rules: Rules) -> float:
    read = total = 0.0
    for a in window:
        role, time = rules.roles.get(a.role), a.share or 1.0
        weights = {}
        if role:
            skip = _inapplicable(a)
            weights = {n: abs(c.weight) for n, c in role.components.items() if n not in skip}
            if not weights:
                continue
        total += time
        if weights and a.share is not None:
            read += time * fsum(w for *_, w in _terms(a, role)) / fsum(weights.values())
    return read / total if total else 0.0


def _course(results: list[_Result]) -> tuple[float, float, float]:
    third, at, found = fsum(r.time for r in results) / 3, 0.0, [0.0] * 3
    for r in results:
        for i in range(3):
            shared = min(at + r.time, (i + 1) * third) - max(at, i * third)
            found[i] += max(0.0, shared) * r.value / third
        at += r.time
    return found[0], found[1], found[2]


def _by_role(results: list[_Result]) -> dict[str, tuple[float, float]]:
    time, found = fsum(r.time for r in results), defaultdict(lambda: (0.0, 0.0))
    for r in results:
        share, credit = found[r.source.role]
        found[r.source.role] = share + r.time / time, credit + r.value * r.time / time
    return dict(found)


def _exposure(
    window: list[Appearance], results: list[_Result], rules: Rules
) -> dict[str, Exposure]:
    """How much may rest on each role's reference. A lost match still counts in its role, and
    one in an unknown role may count in any. Losing evidence can only widen this."""
    names = {a.role for a in window}
    if None in names:
        names = (names | rules.roles.keys()) - {None}
    usual = {r.source.match: r.value for r in results}

    def reach(name: str, gap: float, pick, credit: bool) -> float:
        parts = []
        for a in window:
            value = _bound(a, rules, gap, pick)
            if value is None:
                continue
            value = pick(value, usual.get(a.match, value)) if credit else 1.0
            if a.role != name:
                value = pick(0.0, value) if a.role is None else 0.0
            parts.append(_Result(a, value, a.share or 1.0))
        if not parts:
            return 0.0
        return pick(_extreme_mean(parts, rules, pick, context=c) for c in _contexts(rules))

    ends = ((rules.gap_low, min), (rules.gap_high, max))
    return {
        name: Exposure(*(tuple(reach(name, *end, credit) for end in ends) for credit in (0, 1)))
        for name in sorted(names)
    }


def _assess(windows: dict[str, list[Appearance]], rules: Rules) -> dict[str, Assessment]:
    players = {}
    for player, window in sorted(windows.items()):
        results = _readable(window, rules)
        merit, parts = None, {}
        low, high = _range(window, rules)
        if results:
            plain = _mean((r.value for r in results), (r.time for r in results))
            weighted = _mean((r.value for r in results), (r.weight(rules) for r in results))
            merit, parts = _merit(_extras(window, rules), rules, weighted, plain)
            # Playing as usual is always plausible, however good or poor.
            low, high = min(low, merit), max(high, merit)
        information, coverage = _information(results, rules), _coverage(window, rules)
        shortfalls = []
        if information < rules.least_information:
            shortfalls.append("too little independent playing time")
        if coverage < rules.least_coverage:
            shortfalls.append("too much of the role unread")
        players[player] = Assessment(
            merit=merit,
            parts=parts,
            domains=_domains(results, rules),
            course=_course(results) if results else None,
            low=low,
            high=high,
            error=_error(window, rules),
            standing="insufficient evidence"
            if merit is None
            else "provisional"
            if shortfalls
            else "qualified",
            shortfalls=tuple(shortfalls),
            information=information,
            coverage=coverage,
            appearances=len(window),
            sessions=len({a.session for a in window}),
            equivalent_matches=fsum(r.time for r in results),
            by_role=_by_role(results),
            exposure=_exposure(window, results, rules),
            unread_roles=tuple(
                sorted({a.role for a in window if a.role} - {r.source.role for r in results})
            ),
            **_describe(window, rules),
        )
    return players


def _domains(results: list[_Result], rules: Rules) -> dict[str, float]:
    found, time = defaultdict(list), fsum(r.time for r in results)
    for r in results:
        role = rules.roles[r.source.role]
        terms = _terms(r.source, role)
        used = fsum(w for *_, w in terms) * role.spread * time
        for domain, credit, _ in terms:
            found[domain].append(credit * r.time / used)
    return {domain: fsum(credits) for domain, credits in sorted(found.items())}


def _describe(window: list[Appearance], rules: Rules) -> dict[str, dict]:
    states, gaps, uncredited, research = Counter(), Counter(), Counter(), defaultdict(list)
    for a in window:
        components = rules.roles[a.role].components if a.role in rules.roles else {}
        gaps["role unknown"] += a.role is None
        gaps["role cannot be judged"] += a.role is not None and a.role not in rules.roles
        gaps["time lost"] += a.share is None
        gaps["stakes unknown"] += a.stakes is None
        gaps["controller unknown"] += a.controller == "unknown"
        gaps["unproven claim"] += sum(extra.quality is None for extra in a.extras)
        gaps["already counted"] += sum(extra.counted_in in components for extra in a.extras)
        for name in components.keys() | a.readings.keys():
            reading = a.readings.get(name) or Reading(state="missing")
            if name not in components:
                uncredited[name] += 1
                continue
            states["true zero" if reading.value == 0 else reading.state] += 1
            gaps["component unreadable"] += reading.state in ("missing", "invalid", "disputed")
            component = components[name]
            gaps["not validated"] += component.reliability != "validated"
            gaps["not confirmed for this controller"] += (
                component.reliability == "validated" and not component.credits(a.controller)
            )
        for name, value in a.other_characters.items():
            research[name].append(value)
    return {
        "states": dict(states),
        "gaps": {name: count for name, count in gaps.items() if count},
        "roles": dict(Counter(a.role or "unknown" for a in window)),
        "uncredited": dict(uncredited),
        "other_characters": {name: fsum(values) for name, values in research.items()},
    }


# Steps 11 and 12: the first outcome that applies.


def _highest(merits: Mapping[str, float]) -> tuple[str, ...]:
    top = max(merits.values(), default=None)
    return tuple(sorted(p for p, m in merits.items() if m == top))


def _apart(one: tuple[float, float], other: tuple[float, float]) -> float:
    return max(one[1] - other[0], other[1] - one[0])


def _reference_error(a: Assessment, b: Assessment, rules: Rules) -> float:
    """From the references, which rest on other people in each role, so they err independently.
    A wrong one cancels between people in the same role. Where gaps leave open how much someone
    played a role, the two are as far apart as the gaps allow."""
    parts, none = [], Exposure((0.0, 0.0), (0.0, 0.0))
    for name in sorted(a.exposure.keys() | b.exposure.keys()):
        one, other = (x.exposure.get(name, none) for x in (a, b))
        role, share = rules.roles.get(name), _apart(one.share, other.share)
        if share > 1e-9:
            parts.append(inf if role is None or role.error is None else share * role.error)
        if role:
            parts.append(_apart(one.credit, other.credit) * role.spread_error)
    return hypot(*parts)


def _lead(a: Assessment, b: Assessment, rules: Rules) -> Lead:
    """Two people's errors are added. What one is wrongly given a teammate may lose, and then
    the lead is off by both. The margin so holds however their errors are related."""
    unmeasured = 2 * fsum(rules.unmeasured.values())
    return Lead(
        shown=None if b.merit is None else a.merit - b.merit,
        worst=a.low - b.high - unmeasured,
        needed=rules.margin * hypot(a.error + b.error, _reference_error(a, b, rules)),
    )


def _verdict(players: Mapping[str, Assessment], rules: Rules, complete: bool) -> Verdict:
    """Merit names the leader before anyone asks who has enough evidence. A leader who cannot
    be confirmed is never replaced by the next in line."""
    leaders = _highest({p: a.merit for p, a in players.items() if a.merit is not None})
    leads = {}
    if len(leaders) == 1:
        own = players[leaders[0]]
        leads = {p: _lead(own, a, rules) for p, a in sorted(players.items()) if p != leaders[0]}

    def end(outcome: Outcome, reason: str) -> Verdict:
        return Verdict(outcome, leaders, reason, leads)

    if judged := sorted({p for r in rules.roles.values() for p in r.reference if p in players}):
        return end("undetermined", f"{', '.join(judged)} would be judged against themselves")
    if not complete:
        return end("undetermined", "matches may be missing without a trace")
    if not leaders:
        return end("undetermined", "nobody has readable evidence")
    if len(leaders) > 1:
        return end("undetermined", "exact tie")
    if sum(a.standing == "qualified" for a in players.values()) < 2:
        return end("undetermined", "fewer than two people have sufficient evidence")
    if any(lead.worst <= 0 for lead in leads.values()):
        return end("undetermined", "gaps or unmeasured work could change the leader")
    if any(lead.needed == inf for lead in leads.values()):
        return end(
            "undetermined", "a role someone played, or may have, has no independent reference"
        )
    if own.standing != "qualified":
        return end("provisional", f"the leader has {' and '.join(own.shortfalls)}")
    if any(lead.worst <= lead.needed for lead in leads.values()):
        return end("provisional", "the lead is within the margin for error")
    return end("confirmed", "the lead over everyone exceeds the margin for error")


def benchmark(estimates: Iterable[tuple[float, float]]) -> tuple[float, float]:
    """Decision 16: one expectation from several independent sources, and its standard error.

    Each source comes with its own error, so whoever is known better counts for more. Outside
    players need an error that includes how far this club's style may differ. Club evidence may
    come only from people who are not being compared.
    """
    pairs = [(value, 1 / error**2) for value, error in estimates]
    return _mean(*zip(*pairs, strict=True)), 1 / sqrt(fsum(w for _, w in pairs))
