"""The judging procedure on synthetic input only (Phase 3C). It judges no real player.

Pure functions: no database, collector, clock, file or random numbers. Every undecided number
is a required setting without a default, and no setting can be marked approved. The binding
decisions and open questions are in docs/judging-methodology.md, the choices made here and
their weaknesses in docs/phase-3c.md.
"""

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from math import fsum, sqrt
from statistics import NormalDist
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

NOTICE = "Synthetic experiment. No rule or number is approved. It names no award winner."
METHOD_VERSION = "synthetic-3c-v2"

# Real identifiers never look like this, so real evidence is refused without an adapter.
Synthetic = Annotated[str, Field(pattern=r"^synthetic-.+")]
Number = Annotated[float, Field(allow_inf_nan=False)]
Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Limit = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Fraction = Annotated[float, Field(ge=0, le=1)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, revalidate_instances="always")


# Rules.


class Component(_Model):
    """One statistic a role is judged on, against others who played that role."""

    family: str  # Statistics in one family count some of the same actions.
    weight: Number  # Negative for mistakes.
    expected: Number  # Per full match.
    spread: Positive  # Between full matches.
    error: Limit  # How far `expected` may be wrong, as a standard error.

    @model_validator(mode="after")
    def _check(self) -> "Component":
        if not self.weight:
            raise ValueError("a component without weight credits nothing")
        return self


class Rules(_Model):
    """Every open number. Nothing has a default, and nothing here can be approved."""

    name: str = Field(min_length=1)
    status: Literal["experimental"]
    roles: dict[str, dict[str, Component]] = Field(min_length=1)
    match_cap: Positive  # One result per match stays within this many role spreads.
    # Decision 3: a run of `slump_length` appearances in a row, all below `slump_below`.
    slump_length: Annotated[int, Field(ge=2)]
    slump_below: Number
    slump_weight: Limit
    # Decision 7: weight of the most important match against an ordinary one, and its limit.
    decisive_weight: Annotated[float, Field(ge=1, allow_inf_nan=False)]
    context_limit: Limit
    cover_limit: Limit  # Decision 8a.
    achievement_limit: Limit  # Decision 8b.
    shared_limit: Limit  # For context, cover and achievement together.
    # Decision 5: what an unreadable component might have been, in role spreads.
    gap_low: Number
    gap_high: Number
    # Nominal two-sided normal test level. Actual error requires calibration.
    wrong_leader_risk: Annotated[float, Field(gt=0, lt=1)]

    @model_validator(mode="after")
    def _check(self) -> "Rules":
        if self.gap_low >= self.gap_high:
            raise ValueError("gap_low must be below gap_high")
        for role, components in self.roles.items():
            families = Counter(component.family for component in components.values())
            if not families or max(families.values()) > 1:
                raise ValueError(f"{role}: needs components, at most one from each family")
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
    action: str  # What the player did. One action earns one kind of credit.
    quality: Fraction | None  # None if it is claimed without evidence.


class Appearance(_Model):
    """What is known of one person's own pro in one match."""

    player: Synthetic
    match: Synthetic
    session: Synthetic  # Matches played together share more than chance.
    order: int  # Kickoff order inside the window.
    role: str | None  # The role actually played. None if unknown.
    share: Annotated[float, Field(gt=0, le=1)] | None  # Of the match. None if time was lost.
    readings: dict[str, Reading]  # The own pro only. A component left out is missing, never zero.
    other_characters: dict[str, Number] = {}  # Decision 11: research only, never read below.
    importance: Fraction | None = None  # Stakes and opponent, from ordinary to most important.
    recorded_before_kickoff: bool = False
    extras: tuple[Extra, ...] = ()
    revision: int = 0  # A correction has a higher number and replaces the earlier reading.

    @property
    def stakes(self) -> float | None:
        return self.importance if self.recorded_before_kickoff else None


# Results.


@dataclass(frozen=True)
class Assessment:
    """Merit and evidence stay apart. Neither is computed from the other."""

    merit: float | None  # From readable evidence. None if there is none.
    parts: dict[str, float]  # performance, slump, context, cover, achievement, limited
    low: float  # With every gap at its plausible worst.
    high: float  # With every gap at its plausible best.
    error: float | None  # Approximate error of the weighted performance component.
    appearances: int
    sessions: int
    equivalent_matches: float
    states: dict[str, int]  # Readings by state, with true zeros counted separately.
    gaps: dict[str, int]
    roles: dict[str, int]
    uncredited: dict[str, int]  # Recorded statistics that earn nothing in the role played.
    other_characters: dict[str, float]  # Kept for research.


Outcome = Literal["not supported", "exact tie", "reversal", "separated", "close, stable"]


@dataclass(frozen=True)
class Decision:
    outcome: Outcome
    leaders: tuple[str, ...]
    reason: str
    rivals: tuple[str, ...]  # Who prevents a clearer outcome.
    alternatives: dict[str, tuple[str, ...]]
    players: dict[str, Assessment]
    superseded: int  # Earlier revisions, kept by the caller.
    rules_fingerprint: str
    input_fingerprint: str
    method_version: str = METHOD_VERSION
    notice: str = NOTICE


def resolve(
    evidence: Iterable[Appearance], rules: Rules, alternatives: Sequence[Rules]
) -> Decision:
    """One preselected synthetic window. Alternatives can only weaken the primary result.

    Callers retain source revisions, admission records and settings for reproduction.
    This experiment has no club, calendar, category, control or real-match input path.
    """
    # Copies, constructed instances and edits inside frozen dictionaries bypass validation.
    rules = Rules.model_validate(rules)
    alternatives = tuple(Rules.model_validate(v) for v in alternatives)
    current, superseded = _current(Appearance.model_validate(a) for a in evidence)
    windows: dict[str, list[Appearance]] = defaultdict(list)
    for appearance in current:
        windows[appearance.player].append(appearance)
    for window in windows.values():
        window.sort(key=lambda a: (a.order, a.match))
    players, spreads = _assess(windows, rules)
    others = {}
    outcome, reason, rivals = _outcome(players, spreads, rules)
    lead = _leaders({p: a.merit for p, a in players.items()})
    for number, variant in enumerate(alternatives, 1):
        compared, errors = _assess(windows, variant)
        found = _leaders({p: a.merit for p, a in compared.items()})
        others[f"{number}: {variant.name}"] = found
        if outcome in ("not supported", "exact tie"):
            continue
        status, _, blockers = _outcome(compared, errors, variant)
        if status == "not supported":
            outcome, reason, rivals = status, "an alternative lacks support", blockers
        elif found != lead:
            outcome, reason, rivals = (
                "reversal",
                "an alternative changes the lead",
                set(found) - set(lead),
            )
        elif outcome == "separated" and status == "close, stable":
            outcome, reason, rivals = status, "an alternative cannot separate the lead", blockers
    return Decision(
        outcome=outcome,
        leaders=lead,
        reason=reason,
        rivals=tuple(sorted(rivals)),
        alternatives=others,
        players=players,
        superseded=superseded,
        rules_fingerprint=_fingerprint([rules, *alternatives]),
        input_fingerprint=_fingerprint(sorted(current, key=lambda a: (a.player, a.match))),
    )


def _dump(model: BaseModel) -> str:
    return json.dumps(model.model_dump(mode="json"), sort_keys=True)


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
        actions = {extra.action for extra in a.extras}
        if len(actions) < len(a.extras) or actions.intersection(a.readings):
            raise ValueError("one action is credited twice")
    return list(latest.values()), len(revisions) - len(latest)


# Steps 4 to 6: one result per match.


def _clip(value: float, limit: float) -> float:
    return max(-limit, min(limit, value))


def _match_result(
    a: Appearance, components: Mapping[str, Component], cap: float, gap: float | None
) -> float | None:
    """Output against what the role expects in the time played, never projected to more.

    `gap` stands in for unreadable components. Without it they are left out, which keeps the
    level of the others. None means that nothing could be judged.
    """
    terms, used = [], []
    for name, c in components.items():
        reading = a.readings.get(name)
        if reading is not None and reading.state == "not_applicable":
            continue
        if reading is not None and reading.value is not None and a.share is not None:
            # Compare with expected production over the same exposure. The window
            # weights the standardized rate by actual time, including for early exits.
            residual = reading.value - c.expected * a.share
            terms.append(c.weight * residual / (c.spread * a.share))
        elif gap is None:
            continue
        else:
            terms.append(abs(c.weight) * gap)
        used.append(abs(c.weight))
    if not used:
        return None
    return _clip(fsum(terms) / fsum(used) * _scale(components), cap)


def _scale(components: Mapping[str, Component]) -> float:
    """Gives a role with many components the same spread as one with few, if independent."""
    weights = [abs(c.weight) for c in components.values()]
    return fsum(weights) / sqrt(fsum(w * w for w in weights))


def _bound(a: Appearance, rules: Rules, gap: float, pick) -> float | None:
    """The plausible worst or best match. An unknown role could have been any of them."""
    if a.share is None and any(r.value is not None for r in a.readings.values()):
        # With a count but no denominator even a tiny exposure can reach the cap.
        return pick(-rules.match_cap, rules.match_cap)
    if a.role in rules.roles:
        return _match_result(a, rules.roles[a.role], rules.match_cap, gap)
    if a.role is None:
        found = [_match_result(a, c, rules.match_cap, gap) for c in rules.roles.values()]
        return pick([x for x in found if x is not None], default=None)
    # The rules cannot judge this role, so nothing about the performance is known.
    return _clip(gap * max(map(_scale, rules.roles.values())), rules.match_cap)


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


def _slump(results: list[_Result], rules: Rules) -> float:
    """Share of runs in which every appearance was poor. More appearances do not raise it."""
    poor = [r.value < rules.slump_below for r in results]
    runs = len(poor) - rules.slump_length + 1
    if runs < 1:
        return 0.0
    return sum(all(poor[i : i + rules.slump_length]) for i in range(runs)) / runs


def _merit(
    results: list[_Result],
    extras: dict[str, float],
    rules: Rules,
    weighted: float,
    plain: float | None = None,
) -> tuple[float, dict[str, float]]:
    if plain is None:
        plain = _mean((r.value for r in results), (r.time for r in results))
    parts = {
        "performance": plain,
        "slump": -rules.slump_weight * _slump(results, rules),
        "context": _clip(weighted - plain, rules.context_limit),
        "cover": rules.cover_limit * extras["cover"],
        "achievement": rules.achievement_limit * extras["achievement"],
    }
    wanted = fsum(parts[name] for name in ("context", "cover", "achievement"))
    parts["limited"] = _clip(wanted, rules.shared_limit) - wanted
    return fsum(parts.values()), parts


def _weighted(results: list[_Result], rules: Rules) -> float:
    return _mean((r.value for r in results), (r.weight(rules) for r in results))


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
            low = 0.0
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


def _extras(window: list[Appearance], unproven: float | None) -> dict[str, float]:
    """Average quality, so more occasions alone earn nothing. Claims earn nothing either."""
    found = {}
    for kind in ("cover", "achievement"):
        quality = [e.quality for a in window for e in a.extras if e.kind == kind]
        proven = [q for q in quality if q is not None]
        if unproven is not None:
            proven += [unproven] * (len(quality) - len(proven))
        found[kind] = fsum(proven) / len(proven) if proven else 0.0
    return found


def _readable(window: list[Appearance], rules: Rules) -> list[_Result]:
    results = []
    for a in window:
        if a.role in rules.roles and a.share is not None:
            value = _match_result(a, rules.roles[a.role], rules.match_cap, None)
            if value is not None:
                results.append(_Result(a, value, a.share))
    return results


def _range(window: list[Appearance], rules: Rules) -> tuple[float, float]:
    """Conservative bounds. Merit is monotone in the plain and weighted means, even
    with both limits. Their extrema may occur at different lost durations."""
    ends = []
    for gap, pick, unproven in ((rules.gap_low, min, 0.0), (rules.gap_high, max, 1.0)):
        results = [
            _Result(a, value, a.share or 1.0)
            for a in window
            if (value := _bound(a, rules, gap, pick)) is not None
        ]
        if not results:
            return 0.0, 0.0
        plain = _extreme_mean(results, rules, pick, context=False)
        extreme = _extreme_mean(results, rules, pick, context=True)
        ends.append(_merit(results, _extras(window, unproven), rules, extreme, plain)[0])
    return ends[0], ends[1]


# Step 10: how certain the evidence is.


@dataclass(frozen=True)
class _Spread:
    chance: float  # Variance of a merit from matches and sessions.
    roles: dict[str, float]  # Share of the merit that rests on each role's norms.


def _noise(results: dict[str, list[_Result]]) -> tuple[float, float] | None:
    """Variance between full matches in a session, and between sessions, pooled over people.

    Return None if between-session variation cannot be estimated or the pool is constant.
    """
    inside, between, scale = [], [], []
    rows = groups = people = 0
    for own in results.values():
        sessions = defaultdict(list)
        for r in own:
            sessions[r.source.session].append(r)
        totals = {s: fsum(r.time for r in rs) for s, rs in sessions.items()}
        means = {
            s: _mean((r.value for r in rs), (r.time for r in rs)) for s, rs in sessions.items()
        }
        time = fsum(totals.values())
        centre = _mean(means.values(), totals.values())
        inside.append(
            fsum(r.time * (r.value - means[s]) ** 2 for s, rs in sessions.items() for r in rs)
        )
        between.append(fsum(totals[s] * (means[s] - centre) ** 2 for s in sessions))
        scale.append(time - fsum(t * t for t in totals.values()) / time)
        rows, groups, people = rows + len(own), groups + len(sessions), people + 1
    if not any(any(r.value != own[0].value for r in own) for own in results.values()):
        return None
    if groups <= people or fsum(scale) <= 0:
        return None
    match = fsum(inside) / (rows - groups) if rows > groups else 0.0
    session = max(0.0, (fsum(between) - (groups - people) * match) / fsum(scale))
    return (match, session) if match or session else None


def _spread(own: list[_Result], noise: tuple[float, float], rules: Rules) -> _Spread:
    match, session = noise
    weights = [r.weight(rules) for r in own]
    total = fsum(weights)
    sessions, roles = defaultdict(list), defaultdict(list)
    for r, w in zip(own, weights, strict=True):
        sessions[r.source.session].append(w)
        roles[r.source.role].append(w)
    chance = match * fsum(w * w / r.time for r, w in zip(own, weights, strict=True))
    chance += session * fsum(fsum(w) ** 2 for w in sessions.values())
    return _Spread(chance / total**2, {role: fsum(w) / total for role, w in roles.items()})


def _norm_variance(role: str, rules: Rules) -> float:
    components = rules.roles[role]
    total = fsum(abs(c.weight) for c in components.values())
    parts = (c.weight * c.error / c.spread for c in components.values())
    return fsum(p * p for p in parts) * (_scale(components) / total) ** 2


def _difference(one: _Spread, other: _Spread, rules: Rules) -> float:
    """Standard error of a difference. A wrong norm cancels between people in the same role."""
    shared = fsum(
        (one.roles.get(role, 0.0) - other.roles.get(role, 0.0)) ** 2 * _norm_variance(role, rules)
        for role in one.roles.keys() | other.roles.keys()
    )
    return sqrt(one.chance + other.chance + shared)


def _assess(
    windows: dict[str, list[Appearance]], rules: Rules
) -> tuple[dict[str, Assessment], dict[str, _Spread]]:
    readable = {p: r for p, w in windows.items() if (r := _readable(w, rules))}
    noise = _noise(readable)
    spreads = {p: _spread(r, noise, rules) for p, r in readable.items()} if noise else {}
    players = {}
    for player, window in sorted(windows.items()):
        results = readable.get(player, [])
        merit, parts = None, {}
        if results:
            merit, parts = _merit(results, _extras(window, None), rules, _weighted(results, rules))
        low, high = _range(window, rules)
        if merit is not None:  # Playing as usual is always plausible, however good or poor.
            low, high = min(low, merit), max(high, merit)
        spread = spreads.get(player)
        players[player] = Assessment(
            merit=merit,
            parts=parts,
            low=low,
            high=high,
            error=_difference(spread, _Spread(0.0, {}), rules) if spread else None,
            appearances=len(window),
            sessions=len({a.session for a in window}),
            equivalent_matches=fsum(r.time for r in results),
            **_describe(window, rules),
        )
    return players, spreads


def _describe(window: list[Appearance], rules: Rules) -> dict[str, dict]:
    states, gaps, uncredited, research = Counter(), Counter(), Counter(), defaultdict(list)
    for a in window:
        components = rules.roles.get(a.role, {})
        gaps["role unknown"] += a.role is None
        gaps["role cannot be judged"] += a.role is not None and a.role not in rules.roles
        gaps["time lost"] += a.share is None
        gaps["stakes unknown"] += a.stakes is None
        gaps["unproven claim"] += sum(extra.quality is None for extra in a.extras)
        for name in components.keys() | a.readings.keys():
            reading = a.readings.get(name) or Reading(state="missing")
            if name not in components:
                uncredited[name] += 1
                continue
            states["true zero" if reading.value == 0 else reading.state] += 1
            gaps["component unreadable"] += reading.state in ("missing", "invalid", "disputed")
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


def _leaders(merits: Mapping[str, float | None]) -> tuple[str, ...]:
    known = {p: m for p, m in merits.items() if m is not None}
    top = max(known.values(), default=None)
    return tuple(sorted(p for p, m in known.items() if m == top))


def _outcome(
    players: dict[str, Assessment],
    spreads: dict[str, _Spread],
    rules: Rules,
) -> tuple[Outcome, str, Iterable[str]]:
    merits = {p: a.merit for p, a in players.items() if a.merit is not None}
    if len(merits) < 2:
        return "not supported", "fewer than two people have readable evidence", ()
    if not spreads:
        return "not supported", "need two sessions and measurable pooled variation", ()
    lead = _leaders(merits)
    blocking = {
        rival
        for rival, a in players.items()
        for leader in lead
        if rival != leader
        and (a.high > players[leader].low or (rival not in lead and a.high == players[leader].low))
    }
    if blocking:
        return "not supported", "plausible values for the gaps could change the leader", blocking
    if not _detectable(merits, spreads):
        return "not supported", "the differences are no larger than chance", merits.keys() - {*lead}
    if len(lead) > 1:
        return "exact tie", "equal results", lead
    unreadable = players.keys() - merits.keys()
    if unreadable:
        return "not supported", "no uncertainty estimate for a contender", unreadable
    # Gaussian benchmark only. Pooled estimates, clipping and missingness can all
    # change its actual error rate. See the calibration experiments in Phase 3C.
    needed = NormalDist().inv_cdf(1 - rules.wrong_leader_risk / 2)
    (leader,) = lead
    # The lead must exceed chance even with every gap at its plausible worst. Testing the two
    # apart would let a player gain from losing weak records.
    close = {
        rival
        for rival in merits.keys() - {leader}
        if players[leader].low - players[rival].high
        <= needed * _difference(spreads[leader], spreads[rival], rules)
    }
    if close:
        return "close, stable", "the lead is within the uncertainty", close
    return "separated", "the lead exceeds the uncertainty against everyone", ()


def _detectable(merits: dict[str, float], spreads: dict[str, _Spread]) -> bool:
    """Whether merits differ by more than their own uncertainty would produce on average."""
    precision = {p: 1 / spreads[p].chance for p in merits}
    centre = _mean(merits.values(), precision.values())
    excess = fsum(precision[p] * (m - centre) ** 2 for p, m in merits.items())
    return excess > len(merits) - 1
