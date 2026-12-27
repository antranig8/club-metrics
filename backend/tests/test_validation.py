"""The validation report and the owner's in-game screens, using PostgreSQL."""

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import app.main as cli
import pytest
from app.ingestion.collector import record_baseline
from app.judging.evidence import configured_club, evidence_report
from app.judging.observations import check_observation
from app.judging.policy import DEFAULT_POLICY, load_policy
from app.judging.statistics import CATALOGUE, DECLARED
from app.judging.validation import (
    agreement,
    check_screen_rosters,
    validation_report,
    write_screen_template,
)
from factories import CLUB_ID, OPPONENT_ID, match, player
from test_judging import LEAGUE, NOW

SOUND = {
    "match_event_aggregate_0": "214:2,11:1,217:3,13:3,218:1,14:1,215:15,216:5,6:4,115:1",
    "goals": "2",
}
FRESH = 3000  # Hours after the factories' base time, which is later than DECLARED.
RECORDED = datetime(2027, 3, 1, tzinfo=UTC)


def screen(**statistics):
    return {"statistics": statistics}


@pytest.fixture
def stored(collector, ea, engine, settings, clock) -> int:
    """One old and one fresh match, won 3-1. The second row has a pass surplus."""
    clock.now = RECORDED
    inflated = {
        "match_event_aggregate_0": "215:10,216:2,6:1",
        **{"goals": "1", "assists": "0", "shots": "1", "passesmade": "50", "passattempts": "60"},
    }
    ea.responses[LEAGUE] = [
        match(n, players={"501": player("One", **SOUND), "502": player("Two", **inflated)})
        for n in (FRESH, 1)
    ]
    for raw in ea.responses[LEAGUE]:
        raw["players"][OPPONENT_ID]["901"] |= SOUND | {"goals": "1"}
        raw["players"][OPPONENT_ID]["901"]["match_event_aggregate_0"] = SOUND[
            "match_event_aggregate_0"
        ].replace("214:2", "214:1")
    collector.run()
    return configured_club(engine, settings)


def test_zeros_and_unknowns_never_count_as_agreement():
    pairs = [(0, 0), (1, 1), (2, 1), (0, 1), (None, 1), (1, None)]
    assert agreement(pairs) == {"exact": 1, "nonzero": 3, "both_zero": 1, "unknown": 2}


def test_stored_matches_are_split_by_whether_they_can_test_the_catalogue(stored, engine):
    report = validation_report(engine, stored)["stored"]
    assert match(1)["timestamp"] < DECLARED.timestamp() < match(FRESH)["timestamp"]
    assert [report[label]["matches"] for label in ("exploratory", "fresh")] == [1, 1]
    fresh = report["fresh"]
    assert fresh["rows_by_role"] == {"forward": {"reconciled": 2, "inflated": 1}}
    assert fresh["named_fields"]["goals"]["inflated"]["exact"] == 0
    assert fresh["identities"]["217 = 13+18"] == {"held": 2, "tested": 2}
    assert fresh["identities"]["157 = 36+37"]["tested"] == 0
    # The side's own events are one goal short of its three, which the surplus supplies.
    assert fresh["sides"]["score_explained"]["exact"] == 2
    assert fresh["sides"]["inflated_rows_per_side"] == {"under_eleven": {1: 1, 0: 1}}
    assert fresh["nonzero_rows"]["interceptions"] == {"forward": 3}


def test_a_missing_total_leaves_the_score_check_unknown(collector, ea, engine, settings):
    raw = match(1, players={"501": player("One", passesmade="60", passattempts="70", goals=None)})
    raw["players"][CLUB_ID]["501"]["match_event_aggregate_0"] = "11:1,217:4,215:10,216:2"
    ea.responses[LEAGUE] = [raw]
    collector.run()
    report = validation_report(engine, configured_club(engine, settings))["stored"]["exploratory"]
    assert report["rows_by_role"]["forward"]["inflated"] == 2
    assert report["sides"]["score_explained"]["unknown"] == 1


def test_screens_are_compared_with_both_sources(stored, engine, settings):
    old, new = match(1)["matchId"], match(FRESH)["matchId"]
    raw = {
        "screens": {
            old: {"501": screen(interceptions=4)},
            new: {
                "501": screen(goals=2, interceptions=4, blocks=None) | {"other": {"Steals": 4}},
                "502": screen(goals=0, interceptions=2) | {"other": {"Steals": 1}},
                "999": screen(goals=1),
            },
            "unknown-match": {"501": screen(goals=1)},
        }
    }
    check_observation(raw, NOW)
    record_baseline(engine, settings, raw, RECORDED)
    report = validation_report(engine, stored)["screens"]
    assert (report["players_compared"], report["entries_without_a_row"]) == (3, 2)
    goals = report["statistics"]["goals"]["fresh"]
    # The screen shows the person's own goals, so EA's named total is the source that fails.
    assert goals["by_role"]["forward"]["events"] == agreement([(2, 2), (0, 0)])
    assert goals["by_role"]["forward"]["named"] == agreement([(2, 2), (1, 0)])
    assert [d["row"] for d in goals["disagreements"]] == ["inflated"]
    interceptions = report["statistics"]["interceptions"]
    assert interceptions["exploratory"]["by_role"]["forward"]["events"]["exact"] == 1
    assert interceptions["fresh"]["by_role"]["forward"]["events"]["exact"] == 1
    assert interceptions["fresh"]["fitting_codes"] == []
    assert report["statistics"]["blocks"] == {"status": "experimental", "not_shown": 1}
    assert report["other_labels"]["Steals"]["fitting_codes"] == [6]


def test_a_screen_for_a_row_without_playing_time_is_kept(
    collector, ea, engine, settings, clock, tmp_path
):
    """EA can record zero seconds for someone the game credits with a full match."""
    clock.now = RECORDED
    lost = player("Two", secondsPlayed="0", rating="3.00", userResult="11", goals="0")
    lost |= {f"match_event_aggregate_{bucket}": "" for bucket in range(4)}
    raw = match(FRESH, players={"501": player("One", **SOUND), "502": lost})
    ea.responses[LEAGUE] = [raw]
    collector.run()
    club, match_id = configured_club(engine, settings), raw["matchId"]
    path = tmp_path / "form.json"
    write_screen_template(engine, club, path)
    form = json.loads(path.read_text(encoding="utf-8"))
    form["screens"][match_id]["502"]["statistics"]["goals"] = 1
    observation = check_observation(form, NOW)
    check_screen_rosters(engine, club, observation, RECORDED)
    record_baseline(engine, settings, form, RECORDED)
    report = validation_report(engine, club)
    assert report["screens"]["unmatched"] == []
    (found,) = report["screens"]["statistics"]["goals"]["fresh"]["disagreements"]
    assert (found["screen"], found["named"], found["events"], found["row"]) == (1, 0, None, "none")
    # The stored checks still use rows with playing time only.
    assert sum(sum(c.values()) for c in report["stored"]["fresh"]["rows_by_role"].values()) == 2


def test_a_later_screen_replaces_or_withdraws_an_earlier_one(stored, engine, settings):
    match_id = match(FRESH)["matchId"]
    for entry, compared in (
        (screen(goals=1), 1),
        (screen(goals=2), 1),
        (screen(goals=2), 1),
        (None, 0),
    ):
        record_baseline(engine, settings, {"screens": {match_id: {"501": entry}}}, RECORDED)
        report = validation_report(engine, stored)["screens"]
        assert report["players_compared"] == compared
        if entry:
            found = report["statistics"]["goals"]["fresh"]["by_role"]["forward"]["events"]
            assert found["exact"] == (entry["statistics"]["goals"] == 2)


@pytest.mark.parametrize(
    "entry",
    [screen(goal=1), screen(goals=-1), screen(goals="2"), screen(goals=True), {"goals": 1}],
)
def test_misread_screens_are_refused(entry):
    with pytest.raises(ValueError):
        check_observation({"screens": {"1": {"501": entry}}}, NOW)


def test_evidence_lists_disputed_counts_beside_usable_ones(stored, engine):
    report = evidence_report(engine, stored, load_policy(DEFAULT_POLICY))
    sound, inflated = report["matches"][0]["participants"]
    assert (sound["statistics"], inflated["statistics"]) == ("reconciled", "inflated")
    assert sound["measurements"]["goals"] == 2
    assert set(sound["disputed"]) == {"tackles_completed", "tackles_attempted"}
    assert sound["individual_attribution"] == "unverified"
    assert inflated["disputed"]["goals"] == {"named": 1, "events": 0}
    assert "goals" not in inflated["measurements"]
    assert "interceptions" not in sound["measurements"]


def test_blank_form_shows_no_counts_and_round_trips(
    stored, engine, settings, monkeypatch, capsys, database_url, tmp_path
):
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("EA_CLUB_ID", CLUB_ID)
    monkeypatch.setattr(cli, "make_engine", lambda _: engine)

    class ImportClock:
        @staticmethod
        def now(tz):
            return RECORDED

    monkeypatch.setattr(cli, "datetime", ImportClock)
    path = tmp_path / "private" / "screens.json"
    assert cli.main(["validate", "--template", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["ea_match_id"] == match(FRESH)["matchId"]
    form = json.loads(path.read_text(encoding="utf-8"))
    players = form["screens"][match(FRESH)["matchId"]]
    assert {key: entry["player"] for key, entry in players.items()} == {"501": "One", "502": "Two"}
    assert all(
        value is None for entry in players.values() for value in entry["statistics"].values()
    )
    assert cli.main(["validate", "--template", str(path)]) == 1  # Never overwrites.
    players["501"]["statistics"]["goals"] = 2
    path.write_text(json.dumps(form), encoding="utf-8-sig")  # Some Windows editors add a mark.
    assert cli.main(["baseline", str(path)]) == 0
    capsys.readouterr()
    assert cli.main(["validate"]) == 0
    assert json.loads(capsys.readouterr().out)["screens"]["statistics"]["goals"]["not_shown"] == 1
    path.write_text('{"screens":{},"screens":{}}', encoding="utf-8")
    assert cli.main(["baseline", str(path)]) == 1
    players["901"] = screen(goals=1)
    path.write_text(json.dumps(form), encoding="utf-8")
    assert cli.main(["baseline", str(path)]) == 1
    small = tmp_path / "small.json"
    assert (
        cli.main(
            [
                "validate",
                "--template",
                str(small),
                "--match",
                match(1)["matchId"],
                "--statistics",
                "goals",
                "passes_completed",
            ]
        )
        == 0
    )
    compact = json.loads(small.read_text(encoding="utf-8"))
    assert compact["screens"][match(1)["matchId"]]["501"]["statistics"] == {
        "goals": None,
        "passes_completed": None,
    }
    with pytest.raises(LookupError):
        write_screen_template(engine, stored, tmp_path / "other.json", "1")


def test_inventory_document_matches_the_catalogue():
    text = (Path(__file__).parents[2] / "docs" / "data-inventory.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| `(\w+)` \|[^|]*\| \*{0,2}([a-z_]+)\*{0,2} \|", text, flags=re.M)
    documented = dict(rows)
    assert len(documented) == len(rows)
    assert documented == {statistic.name: statistic.status for statistic in CATALOGUE}


def test_screens_cannot_cross_clubs_or_precede_match(stored, engine, settings):
    new = match(FRESH)["matchId"]
    record_baseline(engine, settings, {"screens": {new: {"501": screen(goals=2)}}}, NOW)
    record_baseline(engine, settings, {"screens": {new: {"901": screen(goals=1)}}}, RECORDED)
    report = validation_report(engine, stored)["screens"]
    assert report["players_compared"] == 0
    assert report["entries_without_a_row"] == 2


def test_screen_provenance_role_and_nonzero_support(stored, engine, settings):
    new = match(FRESH)["matchId"]
    before = validation_report(engine, stored)
    form = {
        "screens": {
            new: {"501": screen(goals=2) | {"position_played": "defender"}, "502": screen(goals=0)}
        }
    }
    record_baseline(engine, settings, form, RECORDED)
    after = validation_report(engine, stored)
    assert before["input_fingerprint"] != after["input_fingerprint"]
    assert after == validation_report(engine, stored)
    report = after["screens"]
    info = report["statistics"]["goals"]["fresh"]
    assert info["by_observed_role"]["defender"]["events"]["exact"] == 1
    assert info["support"]["events"] == {"matches": 1, "players": 1}
    assert info["support"]["named"] == {"matches": 1, "players": 2}
    assert len(report["sources"]) == 2
    assert all(s["snapshot_id"] and s["match_hash"] for s in report["sources"])


def test_blank_and_mislabelled_screens_do_not_replace_a_valid_pair(stored, engine, settings):
    old = match(1)["matchId"]
    for entry in [screen(goals=2), screen(goals=None), screen(goals=3) | {"player": "Wrong"}]:
        record_baseline(engine, settings, {"screens": {old: {"501": entry}}}, RECORDED)
    report = validation_report(engine, stored)["screens"]
    assert (
        report["statistics"]["goals"]["exploratory"]["by_role"]["forward"]["events"]["exact"] == 1
    )


def test_unselected_denominators_and_parallel_score_checks(stored, engine):
    checked = validation_report(engine, stored)["stored"]["fresh"]
    assert checked["named_fields"]["goals"]["all"] == agreement([(2, 2), (1, 0), (1, 1)])
    assert checked["sides"]["score_from_events"]["exact"] == 1
    assert checked["sides"]["score_from_named"]["exact"] == 2


def test_no_events_and_partial_rosters_are_unknown(collector, ea, engine, settings):
    raw = match(
        1,
        players={
            "501": player("One", match_event_aggregate_0=""),
            "502": player(secondsPlayed=None),
        },
    )
    ea.responses[LEAGUE] = [raw]
    collector.run()
    report = validation_report(engine, configured_club(engine, settings))["stored"]["exploratory"]
    assert report["sides"]["score_from_events"]["unknown"] == 1
    assert report["sides"]["score_explained"]["unknown"] == 1
    assert report["sides"]["score_from_named"]["unknown"] == 1


def test_friendly_screens_cannot_support_fresh_competitive_claims(
    collector, ea, clock, engine, settings
):
    clock.now = RECORDED
    raw = match(FRESH, players={"501": player("One", **SOUND)})
    for team in raw["clubs"].values():
        team["matchType"] = "5"
    ea.responses["clubs/matches:friendlyMatch"] = [raw]
    collector.run()
    record_baseline(
        engine, settings, {"screens": {raw["matchId"]: {"501": screen(goals=2)}}}, RECORDED
    )
    result = validation_report(engine, configured_club(engine, settings))
    assert result["stored"]["fresh"]["matches"] == 0
    assert result["stored"]["friendly"]["matches"] == 1
    stats = result["screens"]["statistics"]["goals"]
    assert "fresh" not in stats and stats["friendly"]["matches"] == 1
