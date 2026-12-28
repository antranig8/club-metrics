"""The candidate judging procedure on synthetic input only (Phase 3C). It judges no real player.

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

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

NOTICE = "Synthetic experiment. No rule or number is approved. It names no award winner."
METHOD_VERSION = "synthetic-3c-v3"

# Real identifiers never look like this, so real evidence is refused without an adapter.
Synthetic = Annotated[str, Field(pattern=r"^synthetic-.+")]
Number = Annotated[float, Field(allow_inf_nan=False)]
Positive = Annotated[float, Field(gt=0, allow_inf_nan=False)]
Limit = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Fraction = Annotated[float, Field(ge=0, le=1)]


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
NEVER_CREDITED = frozenset({"rating", "ea_rating", "man_of_the_match", "mom", "motm"})


class Component(_Model):
    """One statistic a role is judged on, against others who played that role."""

    domain: Domain
    family: str  # Statistics in one family count some of the same actions.
    weight: Number  # Negative for mistakes.
    expected: Number  # Per full match.
    spread: Positive  # Between full matches.
    # Decision 14. Only a validated statistic earns merit. Any other is a gap in every match.
    reliability: Literal["validated", "provisional", "disputed", "unavailable"]

    @model_validator(mode="after")
    def _check(self) -> "Component":
        if not self.weight:
            raise ValueError("a component without weight credits nothing")
        return self


class Role(_Model):
    """What a role is judged on. Both numbers come from the group that set the expectations."""

    components: dict[str, Component] = Field(min_length=1)
    spread: Positive  # Of the weighted average of the components, between full matches.
    error: Limit  # Standard error of the role's whole expectation, in role spreads.

    @model_validator(mode="after")
    def _check(self) -> "Role":
        if max(Counter(c.family for c in self.components.values()).values()) > 1:
            raise ValueError("at most one component from each family")
        if NEVER_CREDITED.intersection(self.components):
            raise ValueError("EA's rating and man of the match earn no merit")
        return self


class Rules(_Model):
    """Every open number. Nothing has a default, and nothing here can be approved."""

    name: str = Field(min_length=1)
    status: Literal["experimental"]
    roles: dict[str, Role] = Field(min_length=1)
    match_cap: Positive  # One result per match stays within this many role spreads.
    # Decision 19: the average shortfall of `spell_length` appearances in a row, once more.
    spell_length: Annotated[int, Field(ge=2)]
    spell_weight: Limit
    # Decision 20: weight of the most important match against an ordinary one, and its limit.
    decisive_weight: Annotated[float, Field(ge=1, allow_inf_nan=False)]
    context_limit: Limit
    cover_limit: Limit  # Decision 8a.
    achievement_limit: Limit  # Decision 8b.
    shared_limit: Limit  # Decision 21: for context, cover and achievement together.
    # Decision 22: what an unreadable component might have been, in component spreads.
    gap_low: Number
    gap_high: Number
    # Decision 15: the largest `Assessment.error` that still allows leading.
    qualifying_error: Positive
    # Decision 23: the accepted estimated chance that someone else is truly better.
    wrong_leader_risk: Annotated[float, Field(gt=0, lt=1)]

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
    # Decision 17: the least part of that time plausibly spent on the own pro. It widens the
    # range upward. It never changes merit.
    own_pro_low: Annotated[float, Field(gt=0, le=1)] = 1.0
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


Standing = Literal["qualified", "provisional", "insufficient evidence"]


@dataclass(frozen=True)
class Assessment:
    """Merit and evidence stay apart. Neither is computed from the other."""

    merit: float | None  # From readable evidence. None if there is none.
    parts: dict[str, float]  # performance, spell, context, cover, achievement, limited
    domains: dict[str, float]  # Where the performance comes from, before the match cap.
    low: float  # With every gap at its plausible worst.
    high: float  # With every gap at its plausible best.
    # Approximate error of the average performance, however good it was. An uncertain norm is
    # shared by a role and says nothing about one person's evidence, so it enters the risk only.
    error: float | None
    standing: Standing  # Decision 15. It adds and removes no merit.
    appearances: int
    sessions: int
    equivalent_matches: float
    states: dict[str, int]  # Readings by state, with true zeros counted separately.
    gaps: dict[str, int]
    roles: dict[str, int]
    uncredited: dict[str, int]  # Recorded statistics that earn nothing in the role played.
    other_characters: dict[str, float]  # Kept for research.


Outcome = Literal["confirmed", "provisional", "undetermined"]  # Decision 24.


@dataclass(frozen=True)
class Decision:
    """An analytical outcome. Confirmed means distinguished, not awarded."""

    outcome: Outcome
    leaders: tuple[str, ...]  # Highest merit among the qualified.
    reason: str
    risks: dict[str, float]  # Per rival, the estimated chance of being truly better.
    alternatives: dict[str, tuple[str, ...]]
    players: dict[str, Assessment]
    superseded: int  # Earlier revisions, kept by the caller.
    rules_fingerprint: str
    input_fingerprint: str
    method_version: str = METHOD_VERSION
    notice: str = NOTICE

    @property
    def risk(self) -> float | None:
        """At least the chance that anyone is truly better, if the model holds. None if the
        analysis stopped before anyone could be compared."""
        return min(1.0, fsum(self.risks.values())) if self.risks else None


def resolve(
    evidence: Iterable[Appearance], rules: Rules, alternatives: Sequence[Rules]
) -> Decision:
    """One preselected synthetic window. Alternatives can only weaken the primary result.

    Callers retain source revisions, admission records and settings for reproduction.
    This experiment has no club, calendar, category, control or real-match input path.
    A match known to be lost needs an empty appearance for everyone who may have played.
    """
    # Copies, constructed instances and edits inside frozen dictionaries bypass validation.
    rules = Rules.model_validate(rules)
    alternatives = tuple(Rules.model_validate(v) for v in alternatives)
    current, superseded = _current(Appearance.model_validate(a) for a in evidence)
    outcome, reason, risks, lead, others, players = judge(current, rules, alternatives)
    return Decision(
        outcome=outcome,
        leaders=lead,
        reason=reason,
        risks=risks,
        alternatives=others,
        players=players,
        superseded=superseded,
        rules_fingerprint=_fingerprint([rules, *alternatives]),
        input_fingerprint=_fingerprint(sorted(current, key=lambda a: (a.player, a.match))),
    )


def judge(current: Iterable[Appearance], rules: Rules, alternatives: Sequence[Rules] = ()):
    """Steps 4 to 12 for inputs that `resolve` or a generator has already checked."""
    windows: dict[str, list[Appearance]] = defaultdict(list)
    for appearance in current:
        windows[appearance.player].append(appearance)
    for window in windows.values():
        window.sort(key=lambda a: (a.order, a.match))
    players, spreads = _assess(windows, rules)
    outcome, reason, risks = _outcome(players, spreads, rules)
    lead = _leaders(players)
    others = {}
    for number, variant in enumerate(alternatives, 1):
        compared, errors = _assess(windows, variant)
        found = others[f"{number}: {variant.name}"] = _leaders(compared)
        if outcome == "undetermined":
            continue
        status, why, doubts = _outcome(compared, errors, variant)
        if found != lead:
            outcome, reason = "undetermined", "an alternative changes the lead"
        elif status == "undetermined":
            outcome, reason = status, f"under an alternative, {why}"
        elif status == "provisional" and outcome == "confirmed":
            outcome, reason, risks = status, "an alternative cannot confirm the lead", doubts
    return outcome, reason, risks, lead, others, players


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
    if len({(d.rules_fingerprint, d.method_version) for d in analyses}) > 1:
        raise ValueError("a re-evaluation must use the original rules")
    if override:
        override = Override.model_validate(override)
        if override.selected and override.selected not in analyses[-1].players:
            raise ValueError("the selected player is not in the analysis")
    return Official(tuple(analyses), override)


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


def _terms(
    a: Appearance, role: Role, gap: float | None, share: float | None
) -> list[tuple[str, float, float]]:
    """Domain, credit and weight of each component, against expectations for the time played.

    `gap` stands in for unreadable components. Without it they are left out, which keeps the
    level of the others.
    """
    found = []
    for name, c in role.components.items():
        reading = a.readings.get(name) or Reading(state="missing")
        if reading.state == "not_applicable":
            continue
        if reading.value is not None and share is not None and c.reliability == "validated":
            # Compare with expected production over the same exposure. The window
            # weights the standardized rate by actual time, including for early exits.
            residual = reading.value - c.expected * share
            found.append((c.domain, c.weight * residual / (c.spread * share), abs(c.weight)))
        elif gap is not None:
            found.append((c.domain, abs(c.weight) * gap, abs(c.weight)))
    return found


def _match_result(
    a: Appearance, role: Role, cap: float, gap: float | None, share: float | None = None
) -> float | None:
    """One capped result, never projected to more time. None if nothing could be judged."""
    terms = _terms(a, role, gap, share or a.share)
    if not terms:
        return None
    return _clip(fsum(t for _, t, _ in terms) / fsum(w for *_, w in terms) / role.spread, cap)


def _bound(a: Appearance, rules: Rules, gap: float, pick) -> float | None:
    """The plausible worst or best match. An unknown role could have been any of them."""
    if a.share is None and any(r.value is not None for r in a.readings.values()):
        # With a count but no denominator even a tiny exposure can reach the cap.
        return pick(-rules.match_cap, rules.match_cap)
    if a.role is not None and a.role not in rules.roles:
        # The rules cannot judge this role, so nothing about the performance is known.
        return _clip(gap / min(r.spread for r in rules.roles.values()), rules.match_cap)
    roles = rules.roles.values() if a.role is None else [rules.roles[a.role]]
    shares = [a.share]
    if a.share is not None and a.own_pro_low < 1 and pick is max:
        shares.append(a.share * a.own_pro_low)  # The same actions in less time.
    found = [_match_result(a, r, rules.match_cap, gap, share) for r in roles for share in shares]
    return pick([x for x in found if x is not None], default=None)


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


def _shortfall(contributions: Sequence[float], length: int) -> float:
    """How far whole spells fell below what the role expects, on average over all spells.

    Longer records do not raise it, breaks are ignored, and good spells earn nothing here.
    """
    spells = len(contributions) - length + 1
    if spells < 1:
        return 0.0
    totals = (fsum(contributions[i : i + length]) for i in range(spells))
    return fsum(max(0.0, -total) for total in totals) / (length * spells)


def _merit(
    results: list[_Result],
    extras: dict[str, float],
    rules: Rules,
    weighted: float,
    plain: float,
) -> tuple[float, dict[str, float]]:
    parts = {
        "performance": plain,
        "spell": -rules.spell_weight
        * _shortfall([r.value * r.time for r in results], rules.spell_length),
        "context": _clip(weighted - plain, rules.context_limit),
        "cover": rules.cover_limit * extras["cover"],
        "achievement": rules.achievement_limit * extras["achievement"],
    }
    wanted = fsum(parts[name] for name in ("context", "cover", "achievement"))
    parts["limited"] = _clip(wanted, rules.shared_limit) - wanted
    return fsum(parts.values()), parts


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
            # Lost time counts fully where that is the extreme, and otherwise not at all.
            _Result(a, value, a.share or float((value < 0) == (pick is min)))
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

    def norms(self, rules: Rules, other: "_Spread") -> float:
        """Variance from the norms. A wrong one cancels between people in the same role."""
        return fsum(
            (self.roles.get(r, 0.0) - other.roles.get(r, 0.0)) ** 2 * rules.roles[r].error ** 2
            for r in self.roles.keys() | other.roles.keys()
            if r in rules.roles
        )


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


def _spell_influence(own: list[_Result], rules: Rules) -> list[float]:
    """How much a match also moves merit through the poor spells it is part of."""
    length, spells = rules.spell_length, len(own) - rules.spell_length + 1
    poor = [fsum(r.value * r.time for r in own[i : i + length]) < 0 for i in range(spells)]
    return [
        rules.spell_weight * r.time * sum(poor[max(0, i - length + 1) : i + 1]) / (length * spells)
        if poor
        else 0.0
        for i, r in enumerate(own)
    ]


def _spread(
    own: list[_Result], noise: tuple[float, float], rules: Rules, *, spells: bool = True
) -> _Spread:
    """Everyone varies at least as much as the group. Someone visibly less predictable varies
    as much as their own sessions show, so pooling cannot lend them false certainty.

    `spells` includes the consistency part of merit, which repeats the noise of poor spells.
    """
    match, session = noise
    total = fsum(r.weight(rules) for r in own)
    extra = _spell_influence(own, rules) if spells else [0.0] * len(own)
    weights = [r.weight(rules) / total + e for r, e in zip(own, extra, strict=True)]
    sessions, roles = defaultdict(list), defaultdict(float)
    for r, w in zip(own, weights, strict=True):
        sessions[r.source.session].append((r.value, w))
        roles[r.source.role or "unknown"] += w
    chance = match * fsum(w * w / r.time for r, w in zip(own, weights, strict=True))
    chance += session * fsum(fsum(w for _, w in s) ** 2 for s in sessions.values())
    if len(sessions) > 1:
        centre = _mean((r.value for r in own), weights)
        shown = fsum(fsum((v - centre) * w for v, w in s) ** 2 for s in sessions.values())
        chance = max(chance, shown * len(sessions) / (len(sessions) - 1))
    return _Spread(chance, dict(roles))


def _assess(
    windows: dict[str, list[Appearance]], rules: Rules
) -> tuple[dict[str, Assessment], dict[str, _Spread]]:
    readable = {p: r for p, w in windows.items() if (r := _readable(w, rules))}
    noise = _noise(readable)
    spreads, players = {}, {}
    for player, window in sorted(windows.items()):
        results = readable.get(player, [])
        merit, parts = None, {}
        if results:
            plain = _mean((r.value for r in results), (r.time for r in results))
            weighted = _mean((r.value for r in results), (r.weight(rules) for r in results))
            merit, parts = _merit(results, _extras(window, None), rules, weighted, plain)
        low, high = _range(window, rules)
        if merit is not None:  # Playing as usual is always plausible, however good or poor.
            low, high = min(low, merit), max(high, merit)
        error = None
        if noise:
            # Someone unreadable is as uncertain as their appearances would have left them.
            unread = [_Result(a, high, a.share or 1.0) for a in window]
            spreads[player] = _spread(results or unread, noise, rules)
            if results:
                error = sqrt(_spread(results, noise, rules, spells=False).chance)
        standing = "insufficient evidence"
        if error is not None:
            standing = "qualified" if error <= rules.qualifying_error else "provisional"
        players[player] = Assessment(
            merit=merit,
            parts=parts,
            domains=_domains(results, rules),
            low=low,
            high=high,
            error=error,
            standing=standing,
            appearances=len(window),
            sessions=len({a.session for a in window}),
            equivalent_matches=fsum(r.time for r in results),
            **_describe(window, rules),
        )
    return players, spreads


def _domains(results: list[_Result], rules: Rules) -> dict[str, float]:
    found, time = defaultdict(list), fsum(r.time for r in results)
    for r in results:
        role = rules.roles[r.source.role]
        terms = _terms(r.source, role, None, r.source.share)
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
        gaps["unproven claim"] += sum(extra.quality is None for extra in a.extras)
        for name in components.keys() | a.readings.keys():
            reading = a.readings.get(name) or Reading(state="missing")
            if name not in components:
                uncredited[name] += 1
                continue
            states["true zero" if reading.value == 0 else reading.state] += 1
            gaps["component unreadable"] += reading.state in ("missing", "invalid", "disputed")
            gaps["not validated"] += components[name].reliability != "validated"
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


def _leaders(players: Mapping[str, Assessment]) -> tuple[str, ...]:
    """A thin record cannot lead, however good it looks. It can still prevent a winner."""
    known = {p: a.merit for p, a in players.items() if a.standing == "qualified"}
    top = max(known.values(), default=None)
    return tuple(sorted(p for p, m in known.items() if m == top))


def _outcome(
    players: dict[str, Assessment], spreads: dict[str, _Spread], rules: Rules
) -> tuple[Outcome, str, dict[str, float]]:
    qualified = [p for p, a in players.items() if a.standing == "qualified"]
    if len(qualified) < 2:
        return "undetermined", "fewer than two people have sufficient evidence", {}
    lead = _leaders(players)
    if len(lead) > 1:
        return "undetermined", "exact tie", {}
    (leader,) = lead
    risks = _risks(leader, players, spreads, rules)
    if any(players[p].high >= players[leader].low for p in qualified if p != leader):
        return "undetermined", "plausible values for the gaps could change the leader", risks
    if fsum(risks.values()) > rules.wrong_leader_risk:
        return "provisional", "someone else may truly be better", risks
    return "confirmed", "the estimated risk against everyone together is accepted", risks


def _population(merits: Sequence[float], chances: Sequence[float]) -> tuple[float, float]:
    """Average level and variance of true levels in this group (Paule and Mandel, 1982)."""

    def fit(between: float) -> tuple[float, float]:
        weights = [1 / (c + between) for c in chances]
        centre = _mean(merits, weights)
        return centre, fsum(w * (m - centre) ** 2 for m, w in zip(merits, weights, strict=True))

    low, high = 0.0, (max(merits) - min(merits)) ** 2
    if fit(low)[1] <= len(merits) - 1:
        return fit(low)[0], 0.0
    for _ in range(40):
        middle = (low + high) / 2
        low, high = (middle, high) if fit(middle)[1] > len(merits) - 1 else (low, middle)
    return fit(high)[0], high


def _risks(
    leader: str, players: dict[str, Assessment], spreads: dict[str, _Spread], rules: Rules
) -> dict[str, float]:
    """For each rival, the chance of a higher true level, with all gaps against the leader.

    The less is known of someone, the closer to the group they are assumed to be. This serves
    confidence alone. Merit is never adjusted. Adding the chances up covers all rivals at once.
    """
    known = [p for p, a in players.items() if a.merit is not None]
    centre, between = _population(
        [players[p].merit for p in known], [spreads[p].chance for p in known]
    )
    if not between:  # Nothing shows that anyone truly differs.
        return {p: 1.0 for p in players if p != leader}

    def level(player: str, merit: float) -> tuple[float, float]:
        trust = between / (between + spreads[player].chance)
        return centre + trust * (merit - centre), between * (1 - trust)

    best, doubt = level(leader, players[leader].low)
    risks = {}
    for rival in players.keys() - {leader}:
        theirs, more = level(rival, players[rival].high)
        norms = spreads[leader].norms(rules, spreads[rival])
        risks[rival] = NormalDist(best - theirs, sqrt(doubt + more + norms)).cdf(0)
    return dict(sorted(risks.items()))


def benchmark(estimates: Iterable[tuple[float, float]]) -> tuple[float, float]:
    """Decision 16: one expectation from the club and from others, and its standard error.

    Each estimate comes with its own error, so whoever is known better counts for more. The
    club's error must include that its few players in a role may all be good, or all poor.
    """
    pairs = [(value, 1 / error**2) for value, error in estimates]
    return _mean(*zip(*pairs, strict=True)), 1 / sqrt(fsum(w for _, w in pairs))
