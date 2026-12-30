"""The seal on unseen matches and the nine checks frozen for them. Every value is invented."""

import json
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta

import pytest
from app.db.models import Match
from factories import CLUB_ID, OPPONENT_ID, match, player
from sqlalchemy import event, func, select, update
from sqlalchemy.orm import Session
from test_scripts import evidence, row, seal


def split(person: dict) -> dict:
    """Shots on target, also counted inside and outside the area as EA does."""
    return person | {"match_event_aggregate_1": "13:2"}


P, Q = split(row("P1", 10)), split(row("P2", 10))
ANY = split(row("P3", 10, surplus=30))
WITHOUT_TIME = player("P4", secondsPlayed="0")


def side(number: int, *squad: dict, goals: int = 3, opponents=()) -> Match:
    raw = match(number, (goals, 1), {str(i): person for i, person in enumerate(squad)})
    raw["players"][OPPONENT_ID] = {f"9{i}": person for i, person in enumerate(opponents)}
    return Match(ea_match_id=str(number), raw=raw, played_at=datetime(2026, 12, number, tzinfo=UTC))


def checks(*squad: dict, **options) -> dict:
    return seal.archive_checks([side(1, *squad, **options)])["checks"]


def ratio(check: dict) -> tuple[int, int]:
    return check["held"], check["tested"]


def test_the_ordinary_case_holds_and_two_zeros_support_nothing():
    found = checks(P, Q, ANY)
    held = {name for name, c in found.items() if c["result"] == "held"}
    assert held == {
        *("goals_agree", "shots_agree", "one_surplus_on_a_short_side", "score_rebuilt"),
        "217 = 13+18",
    }
    assert {c["result"] for name, c in found.items() if name not in held} == {"untested"}
    assert found["assists_agree"]["both_zero"] == 2
    assert found["goals_agree"]["excluded"] == {"surplus": 1}


@pytest.mark.parametrize(
    ("name", "squad", "goals", "expected"),
    [
        ("goals_agree", [P | {"goals": "2"}, Q, ANY], 3, (1, 2)),
        ("shots_agree", [P | {"shots": "3"}, Q, ANY], 3, (1, 2)),
        ("assists_agree", [P | {"assists": "1"}, Q, ANY], 3, (0, 1)),
        ("one_surplus_on_a_short_side", [P, Q, P], 3, (0, 1)),
        ("one_surplus_on_a_short_side", [P, ANY, ANY], 3, (0, 1)),
        ("no_surplus_on_a_full_side", [*[P] * 10, ANY], 11, (0, 1)),
        ("score_rebuilt", [P, ANY], 3, (0, 1)),
        ("217 = 13+18", [row("P1", 10), Q, ANY], 3, (2, 3)),
        ("157 = 36+37", [P | {"match_event_aggregate_2": "36:1"}, Q, ANY], 3, (0, 1)),
        ("219 = 99+100+101+102+103", [P | {"match_event_aggregate_2": "99:1"}, Q, ANY], 3, (0, 1)),
    ],
)
def test_one_failure_refutes_each_check_and_only_that_one(name, squad, goals, expected):
    found = checks(*squad, goals=goals)
    assert ratio(found[name]) == expected
    assert [other for other, c in found.items() if c["result"] == "refuted"] == [name]


def test_a_full_side_without_a_surplus_holds():
    assert ratio(checks(*[P] * 11, goals=11)["no_surplus_on_a_full_side"]) == (1, 1)


def test_nothing_outside_the_nine_checks_is_read_or_changes_them(monkeypatch):
    """Review of 398ef39. Code 216 alone reversed two results, and 105:X removed a side."""
    parsed = []
    original = seal.to_count
    monkeypatch.setattr(seal, "to_count", lambda value: parsed.append(value) or original(value))
    other = {
        "match_event_aggregate_3": "105:777,106:X,107:777,108:777,109:777,110:777,216:777,4:777",
        **dict.fromkeys(
            ("rating", "saves", "tacklesmade", "tackleattempts", "passattempts"), "777"
        ),
    }
    before = checks(P, Q, ANY), checks(*[P] * 10, ANY)
    after = checks(P, Q, ANY | other), checks(*[P | other] * 10, ANY | other)
    assert after == before
    assert parsed and not {"777", "X"} & set(parsed)
    # The number of named shots cannot decide who has a surplus either.
    assert ratio(checks(P, ANY, ANY | {"shots": "3"})["one_surplus_on_a_short_side"]) == (0, 1)


@pytest.mark.parametrize(
    ("change", "kind"),
    [
        ({"passesmade": "12"}, "ordinary"),
        ({"passesmade": "8"}, "ordinary"),
        ({"passesmade": "13"}, "surplus"),
        ({"passesmade": "7"}, "deficit"),
        ({"passesmade": "0"}, "blank"),
        ({"passesmade": "0", "match_event_aggregate_0": "214:1"}, "no_passes"),
        ({"passesmade": None}, "unreadable"),
        ({"match_event_aggregate_3": None}, "unreadable"),
        ({"match_event_aggregate_3": "215:X"}, "unreadable"),
    ],
)
def test_completed_passes_alone_group_a_row(change, kind):
    assert seal.Person(P | change).kind == kind
    assert seal.Person(P | change | {"goals": "9", "shots": "0", "tacklesmade": "1"}).kind == kind
    expected = {"surplus": 2} if kind == "surplus" else {"surplus": 1, kind: 1}
    expected.pop("ordinary", None)
    assert checks(P | change, Q, ANY)["goals_agree"]["excluded"] == expected


def test_a_row_without_named_counts_is_left_out_whatever_else_it_says():
    blank = dict.fromkeys(("goals", "shots", "assists", "passesmade", "tackleattempts"), "0")
    for tackles in ("0", "1"):
        found = checks(P, Q, ANY, P | blank | {"tacklesmade": tackles})
        assert ratio(found["goals_agree"]) == (2, 2)
        assert found["goals_agree"]["excluded"] == {"blank": 1, "surplus": 1}
        assert found["one_surplus_on_a_short_side"]["excluded"] == {"blank": 1, "no_rows": 1}


@pytest.mark.parametrize(("seconds", "why"), [("0", "zero_time"), (None, "unknown_time")])
def test_a_lost_or_unknown_time_is_excluded_and_counted(seconds, why):
    for squad, opponents in (([P, Q, ANY], [P]), ([P, Q, ANY, P], [])):
        people = opponents or squad
        people[-1] = people[-1] | {"secondsPlayed": seconds}
        found = checks(*squad, opponents=opponents)
        assert ratio(found["goals_agree"]) == (2, 2)
        assert found["goals_agree"]["excluded"][why] == 1
        assert found["217 = 13+18"]["excluded"] == {why: 1}
        # Both sides of that match lose their score check.
        assert (found["score_rebuilt"]["tested"], found["score_rebuilt"]["excluded"][why]) == (0, 2)
        assert found["one_surplus_on_a_short_side"]["excluded"][why] == 1


def test_an_unreadable_score_is_not_a_failure():
    unreadable = side(1, P, Q, ANY)
    unreadable.raw["clubs"][CLUB_ID]["goals"] = None
    score = seal.archive_checks([unreadable])["checks"]["score_rebuilt"]
    assert (score["result"], score["unreadable"]) == ("untested", 1)


def test_sessions_that_say_something_are_counted_for_each_check():
    quiet = split(row("P1", 10)) | {"goals": "0", "match_event_aggregate_0": "217:2,215:10"}
    found = seal.archive_checks([side(1, P, Q, ANY), side(2, quiet, quiet, ANY, goals=1)])
    assert (found["matches"], found["sessions"]) == (2, 2)
    assert found["checks"]["goals_agree"]["informative_sessions"] == 1
    assert found["checks"]["one_surplus_on_a_short_side"]["informative_sessions"] == 2


def test_a_session_ends_with_a_long_break():
    start = datetime(2026, 12, 1, 20, tzinfo=UTC)
    assert seal.sessions(start + timedelta(hours=h) for h in (7.5, 0, 1, 4)) == [1, 1, 1, 2]
    assert seal.sessions([]) == []


# With a database.


@pytest.fixture
def cohort(collector, engine, settings, tmp_path):
    """One opened match, and one exactly at the start of the seal."""
    collector.run()
    move(engine, seal.SEALED_FROM)
    path = tmp_path / "cohort.json"
    assert seal.record(engine, settings, path) == {
        **{"opened": 1, "sealed": 1},
        **{"sessions": 1, "left_out": 0},
    }
    return path


def last():
    return select(func.max(Match.id)).scalar_subquery()


def move(engine, when, which=None):
    with engine.begin() as connection:
        connection.execute(update(Match).where(Match.id == last()).values(played_at=when))


def change(engine, **values):
    with engine.begin() as connection:
        connection.execute(update(Match).where(Match.id == last()).values(**values))


@contextmanager
def watched(engine):
    """Every match object that is loaded, and every statement that touches a payload."""
    loaded, statements = [], []

    def on_load(target, _context):
        loaded.append(target.id)

    def on_execute(_connection, _cursor, statement, parameters, _context, _many):
        if "matches.raw" in statement:
            statements.append((statement, str(parameters)))

    event.listen(Match, "load", on_load)
    event.listen(engine, "before_cursor_execute", on_execute)
    try:
        yield loaded, statements
    finally:
        event.remove(Match, "load", on_load)
        event.remove(engine, "before_cursor_execute", on_execute)


def test_the_report_never_asks_for_a_sealed_payload(cohort, engine, settings):
    listed = seal.load_cohort(cohort, settings)
    ((opened, _),), ((sealed, _),) = listed.opened.items(), listed.sealed.items()
    with watched(engine) as (loaded, statements):
        before = evidence.report(engine, settings, listed)
    assert (before["matches"], before["sealed"]) == (1, {"matches": 1, "sessions": 1})
    with Session(engine) as session:
        assert loaded == [session.scalar(select(Match.id).filter_by(ea_match_id=opened))]
    selection, payloads = statements
    assert (
        selection[0].count("matches.raw")
        == 1
        == selection[0].count("jsonb_path_query_array(matches.raw")
    )
    assert opened in payloads[1] and sealed not in payloads[1]

    # Another value and another revision show nowhere, not even in the fingerprint.
    with Session(engine) as session:
        raw = json.loads(json.dumps(session.scalar(select(Match.raw).where(Match.id == last()))))
    raw["players"][CLUB_ID]["501"]["shots"] = "9"
    change(engine, raw=raw, content_hash="f" * 64)
    assert evidence.report(engine, settings, listed) == before


def test_a_corrected_time_or_a_new_match_opens_nothing(cohort, engine, settings):
    listed = seal.load_cohort(cohort, settings)
    before = evidence.report(engine, settings, listed)
    move(engine, seal.SEALED_FROM - timedelta(seconds=1))
    with watched(engine) as (loaded, _):
        moved = evidence.report(engine, settings, listed)
    assert len(loaded) == 1
    for name in ("matches", "sealed", "archive_checks", "our_rows_by_role", "source_differences"):
        assert moved[name] == before[name]
    assert before["unlisted"] == 0
    unlisted = evidence.report(engine, settings, listed.model_copy(update={"sealed": {}}))
    assert (unlisted["matches"], unlisted["unlisted"]) == (1, 1)


def test_a_changed_opened_match_stops_the_report(cohort, engine, settings):
    listed = seal.load_cohort(cohort, settings)
    wrong = listed.model_copy(update={"opened": dict.fromkeys(listed.opened, "0" * 64)})
    with pytest.raises(seal.SealError, match="revised"):
        evidence.report(engine, settings, wrong)
    with pytest.raises(seal.SealError, match="moved in time"):
        evidence.report(engine, settings, listed.model_copy(update={"opened": listed.sealed}))
    with pytest.raises(seal.SealError, match="missing"):
        evidence.report(engine, settings, listed.model_copy(update={"opened": {"1": "0" * 64}}))


@pytest.fixture
def run_once(engine, settings, monkeypatch):
    """`open` as the reviewed code, on this small cohort, with a role that can only read."""
    monkeypatch.setattr(seal, "reviewed_code", lambda: "reviewed")
    monkeypatch.setattr(seal, "DECLARED", {"opened": 1, "sealed": 1, "sessions": 1})

    def only_read(connection):
        connection.exec_driver_sql("set local role pg_read_all_data")

    def run(path, commit="reviewed", approval="owner", reader=True):
        if reader:
            event.listen(engine, "begin", only_read)
        try:
            return seal.open_once(
                engine, settings, path, commit=commit, operator="tester", approval=approval
            )
        finally:
            if reader:
                event.remove(engine, "begin", only_read)

    return run


def test_the_sealed_matches_open_once(cohort, run_once):
    result = json.loads(run_once(cohort).read_text(encoding="utf-8"))
    assert (result["matches"], result["sessions"], len(result["checks"])) == (1, 1, 9)
    log = json.loads(cohort.with_suffix(".attempt.json").read_text(encoding="utf-8"))
    assert (log["status"], log["commit"], log["cohort"]["sealed"]) == ("finished", "reviewed", 1)
    with pytest.raises(seal.SealError, match="already used"):
        run_once(cohort)


def test_nothing_is_opened_unless_everything_is_as_declared(
    cohort, run_once, engine, settings, monkeypatch
):
    def refused(message, **options):
        with watched(engine) as (loaded, statements), pytest.raises(seal.SealError, match=message):
            run_once(cohort, **options)
        assert not loaded and all("jsonb_path_query_array" in s for s, _ in statements)
        assert not cohort.with_suffix(".attempt.json").exists()

    refused("reviewed commit", commit="another")
    refused("approval", approval=" ")
    refused("only read", reader=False)
    monkeypatch.setitem(seal.DECLARED, "sealed", 16)
    refused("declared")
    monkeypatch.setitem(seal.DECLARED, "sealed", 1)
    change(engine, content_hash="f" * 64)
    refused("revised")
    listed = json.loads(cohort.read_text(encoding="utf-8"))
    cohort.write_text(json.dumps(listed | {"sealed": {}}), encoding="utf-8")
    refused("record lacks")


def test_an_interrupted_opening_is_kept_and_not_repeated(cohort, run_once, monkeypatch):
    def fail(_matches):
        raise ValueError("a private value")

    monkeypatch.setattr(seal, "archive_checks", fail)
    with pytest.raises(ValueError, match="private"):
        run_once(cohort)
    log = cohort.with_suffix(".attempt.json").read_text(encoding="utf-8")
    assert json.loads(log)["status"] == "interrupted" and "private" not in log
    with pytest.raises(seal.SealError, match="already used"):
        run_once(cohort)


def test_records_of_two_stores_must_agree(cohort, tmp_path):
    one = json.loads(cohort.read_text(encoding="utf-8"))
    ((key, digest),) = one["sealed"].items()

    def merged(name, **changes):
        other = tmp_path / f"{name}.json"
        other.write_text(json.dumps(one | changes), encoding="utf-8")
        return seal.reconcile([cohort, other], tmp_path / f"{name}-out.json")

    assert merged("more", sealed={key: digest, "77": "a" * 64}) == {"opened": 1, "sealed": 2}
    with pytest.raises(seal.SealError, match="revisions"):
        merged("revised", sealed={key: "a" * 64})
    with pytest.raises(seal.SealError, match="opened in one"):
        merged("moved", opened=one["opened"] | {key: digest}, sealed={})
    with pytest.raises(seal.SealError, match="one club"):
        merged("other", ea_club_id="5")
    with pytest.raises(FileExistsError):
        merged("more")


def test_a_record_belongs_to_one_declaration_and_club(cohort, settings):
    listed = json.loads(cohort.read_text(encoding="utf-8"))
    with pytest.raises(seal.SealError, match="another club"):
        seal.load_cohort(cohort, settings.model_copy(update={"ea_club_id": "5"}))
    with pytest.raises(ValueError, match="another declaration"):
        seal.Cohort.model_validate(listed | {"sealed_until": "2027-01-01T00:00:00Z"})
    with pytest.raises(ValueError, match="both opened and sealed"):
        seal.Cohort.model_validate(listed | {"opened": listed["sealed"]})


@pytest.mark.parametrize(
    ("script", "arguments"),
    [
        (evidence, ["--o"]),
        (evidence, ["--open-sealed"]),
        (seal, ["op"]),
        (seal, ["open", "--co", "x"]),
    ],
)
def test_no_shortened_command_opens_anything(script, arguments, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["script", *arguments])
    with pytest.raises(SystemExit) as stopped:
        script.main()
    assert stopped.value.code == 2
