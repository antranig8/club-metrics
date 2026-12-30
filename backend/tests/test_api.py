"""The private application. It may show less than is stored, and never more than is proven."""

import json
from datetime import UTC, datetime, timedelta
from secrets import token_hex
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from app import main as cli
from app.api import server
from app.api.schemas import Appearance, PlayerProfile
from app.api.server import create_app, require_reader
from app.config import AppSettings, Settings
from app.db.session import make_engine
from app.ingestion.collector import record_baseline
from app.judging import classification
from app.judging.classification import classify_club
from app.judging.evidence import configured_club
from app.judging.statistics import DECLARED
from conftest import ROOT, plain_url
from factories import CLUB_ID, NO_FLAGS, OPPONENT_ID, match, player
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, OperationalError

LEAGUE = "clubs/matches:leagueMatch"
AGREED = "214:2,11:1,217:3,218:1,215:15,216:5"  # Matches the factory's named values.
SURPLUS = "214:2,11:1,217:3,218:1,215:10,216:4"


@pytest.fixture
def browse(engine, settings, clock):
    """A client of the application, with settings that differ from the defaults."""

    def open_app(**changes):
        config = AppSettings(
            _env_file=None,
            APP_DATABASE_URL=settings.database_url,
            ea_club_id=settings.ea_club_id,
            **changes,
        )
        app = create_app(engine, config, clock=clock)
        return TestClient(app, base_url="http://127.0.0.1")

    return open_app


@pytest.fixture
def archive(collector, ea, engine, settings, clock):
    clock.now = datetime(2026, 12, 1, tzinfo=UTC)
    squad = {
        "501": player("Zelda", match_event_aggregate_0=AGREED),
        "502": player("adam", match_event_aggregate_0=SURPLUS, rating="9.90"),
        "503": player("Mia", secondsPlayed="0", rating="3.00"),
    }
    ea.responses[LEAGUE] = [match(2, players=squad), match(1)]
    friendly = match(3, goals=(2, 2), players={"501": squad["501"]}, flags=(NO_FLAGS, NO_FLAGS))
    for club in friendly["clubs"].values():
        club["matchType"] = "5"
    ea.responses["clubs/matches:friendlyMatch"] = [friendly]
    collector.run()
    classify_club(engine, configured_club(engine, settings), clock.now)


def get(client, path, status=200):
    response = client.get(path)
    assert response.status_code == status, response.text
    return response.json()


def test_overview_separates_what_is_stored_from_what_ea_counted(browse, archive):
    overview = get(browse(), "/api/overview")
    friendly, league = overview["records"]
    assert (friendly["category"], friendly["draws"], friendly["goals_for"]) == ("friendly", 1, 2)
    assert (league["matches"], league["wins"], league["unknown"]) == (2, 2, 0)
    assert (friendly["clean_sheets"], league["clean_sheets"]) == (0, 0)
    assert overview["season"]["games"] == 40  # EA's own count, never merged with ours.
    assert overview["coverage"]["up_to_date"]
    assert sum(overview["evidence"]["states"].values()) == 6


def test_match_history_is_paged_newest_first(browse, archive):
    client = browse()
    page = get(client, "/api/matches?limit=2")
    assert (page["total"], [m["id"] for m in page["matches"]]) == (3, ["9000003", "9000002"])
    assert page["matches"][0]["result_from_score"] and not page["matches"][1]["result_from_score"]
    assert page["matches"][1]["category"] == {"value": "league", "certainty": "verified"}
    assert [m["id"] for m in get(client, "/api/matches?offset=2")["matches"]] == ["9000001"]
    assert get(client, "/api/matches?category=playoff")["total"] == 0
    for bad in ("limit=0", "limit=101", "offset=-1", "category=cup", "result=won"):
        get(client, f"/api/matches?{bad}", 422)


def test_match_history_can_be_narrowed_without_losing_sight_of_the_rest(browse, archive):
    client = browse()
    everything = get(client, "/api/matches")
    newest, middle, _ = everything["matches"]
    drawn = get(client, "/api/matches?result=draw&limit=1")
    assert [m["id"] for m in drawn["matches"]] == ["9000003"]
    # The records describe the selection, the dates the whole archive.
    assert [(r["category"], r["matches"]) for r in drawn["records"]] == [("friendly", 1)]
    assert (drawn["first"], drawn["last"]) == (everything["first"], everything["last"])
    assert get(client, "/api/matches?result=unknown")["total"] == 0
    # The start belongs to a period and its end does not.
    get(client, "/api/matches?start=2026-09-21T10:00:00", 422)  # Which time zone?
    period = f"start={middle['played_at']}&end={newest['played_at']}"
    assert [m["id"] for m in get(client, f"/api/matches?{period}")["matches"]] == ["9000002"]
    assert get(client, "/api/matches/9000002")["club"] == get(client, "/api/overview")["club"]


def test_a_match_shows_both_sources_and_never_picks_one(browse, archive):
    detail = get(browse(), "/api/matches/9000002")
    adam, mia, zelda = detail["appearances"]  # By name, not by rating.
    assert (adam["evidence"], mia["evidence"], zelda["evidence"]) == (
        "inflated",
        "unrecorded",
        "reconciled",
    )
    statistics = {s["name"]: s for s in adam["statistics"]}
    assert statistics["passes_completed"] == {
        "name": "passes_completed",
        "state": "disputed",
        "value": None,
        "named": 15,
        "events": 10,
        "attribution": "unverified",
    }
    assert (statistics["goals"]["state"], statistics["goals"]["value"]) == ("agreed", 2)
    assert (statistics["tackles_completed"]["state"], statistics["tackles_completed"]["value"]) == (
        "one_source",
        None,
    )
    # No recorded time: EA's placeholder rating and zeros are not a performance.
    assert (mia["ea_rating"], mia["statistics"]) == (None, [])


def test_eas_opinion_of_real_players_needs_approval(browse, archive):
    paths = ("/api/matches/9000002", "/api/players/502")
    match, profile = (get(browse(), path) for path in paths)
    assert not match["shows_rating"] and not profile["shows_rating"]
    assert "9.9" not in f"{match}{profile}"
    rows = [*match["appearances"], *(row["appearance"] for row in profile["appearances"])]
    assert {(r["ea_rating"], r["ea_man_of_the_match"]) for r in rows} == {(None, None)}
    match, profile = (get(browse(app_show_ea_rating=True), path) for path in paths)
    assert match["shows_rating"] and profile["shows_rating"]
    assert match["appearances"][0]["ea_rating"] == 9.9


def test_corrections_and_players_they_removed_stay_visible(browse, archive, collector, ea, clock):
    corrected = match(2, goals=(4, 1), players={"501": player("Zelda")})
    ea.responses[LEAGUE] = [corrected, match(1)]
    clock.advance(600)
    collector.run()
    detail = get(browse(), "/api/matches/9000002")
    assert (detail["match"]["corrections"], len(detail["corrected_at"])) == (1, 1)
    evidence = {a["player"]: a["evidence"] for a in detail["appearances"]}
    assert evidence["adam"] == evidence["Mia"] == "removed_by_correction"
    [adam] = [a for a in detail["appearances"] if a["player"] == "adam"]
    assert adam["statistics"] == [] and adam["ea_rating"] is None


def test_outdated_conclusions_are_withheld(browse, archive, monkeypatch):
    monkeypatch.setattr(classification, "RULE_VERSION", "next")
    [newest, *_] = get(browse(), "/api/matches")["matches"]
    assert newest["category"] == {"value": None, "certainty": "unavailable"}


def test_players_are_listed_by_name_and_described_without_totals(browse, archive):
    client = browse()
    assert [p["name"] for p in get(client, "/api/players")] == [
        "adam", "Mia", "Zelda",
    ]  # fmt: skip
    profile = get(client, "/api/players/501")
    assert profile["positions"] == {"forward": 3} and profile["recorded_seconds"] == 16200
    assert [a["match_id"] for a in profile["appearances"]] == ["9000003", "9000002", "9000001"]
    assert get(client, "/api/players/501?offset=1&limit=1")["appearances"][0]["match_id"] == (
        "9000002"
    )
    # Totals, averages and ranks of a statistic are not part of the application.
    assert PlayerProfile.model_fields.keys() == {
        "player", "positions", "recorded_seconds", "shows_rating", "evidence", "offset",
        "appearances",
    }  # fmt: skip


def test_the_squad_is_eas_member_list_and_never_an_order_of_merit(
    browse, archive, collector, ea, clock
):
    members = [{"name": n} for n in ("Zelda", "newcomer", "adam", "Bea")]
    ea.responses["members/stats"] = {"members": members}
    clock.now += timedelta(days=1)
    collector.run()
    # Mia left. Bea and newcomer have no stored match, so there is no page to open.
    assert get(browse(), "/api/roster") == {
        "members": [
            {"name": "adam", "id": "502", "shirt": None},
            {"name": "Bea", "id": None, "shirt": None},
            {"name": "newcomer", "id": None, "shirt": None},
            {"name": "Zelda", "id": "501", "shirt": None},
        ],
        "some_placed_last": False,
    }
    placed = get(
        browse(app_squad_last="bea, adam, nobody", app_hidden_players="501"), "/api/roster"
    )
    assert [p["name"] for p in placed["members"]] == ["newcomer", "Bea", "adam"]
    assert placed["some_placed_last"] is True
    # A name on the list proves no identity, so a number waits for the first stored match.
    numbered = browse(app_shirt_numbers="Adam: 9, newcomer:95")
    shirts = {p["name"]: p["shirt"] for p in get(numbered, "/api/roster")["members"]}
    assert shirts == {"adam": 9, "Bea": None, "newcomer": None, "Zelda": None}
    assert get(numbered, "/api/players/502")["player"]["shirt"] == 9
    for wrong in ("adam", "adam:0", "adam:100", "adam:9,", "9:adam"):
        with pytest.raises(ValidationError):
            browse(app_shirt_numbers=wrong)
    unseen = browse(app_hidden_players="newcomer")
    assert "newcomer" not in unseen.get("/api/roster").text


def test_a_page_opened_before_the_roster_existed_gets_the_same_people(browse, archive, play, clock):
    """Such a page reads a list. It must neither break nor see anyone who is hidden by now."""
    play(members=["Zelda", "adam", "Mia"])
    client = browse(app_hidden_players="502", app_informed_at=clock.now, app_squad_last="mia")
    play(members=["Zelda", "adam", "Mia", "Newcomer"])
    old = get(client, "/api/squad")
    assert isinstance(old, list) and [p["name"] for p in old] == ["Zelda", "Mia"]
    assert old == get(client, "/api/roster")["members"]


# --- The evidence hold -------------------------------------------------------------------

HIDDEN_WHILE_HELD = {name for name in Appearance.model_fields} - {"player_id", "player", "held"}


def test_held_values_never_leave_the_server(browse, archive, engine, settings, clock):
    hold = {"app_hold_after": datetime(2020, 1, 1, tzinfo=UTC)}
    client = browse(**hold)
    empty = Appearance(player_id="x", player="x", held=True).model_dump(include=HIDDEN_WHILE_HELD)

    def appearances():
        yield from get(client, "/api/matches/9000002")["appearances"]
        for person in ("501", "502", "503"):
            for own in get(client, f"/api/players/{person}")["appearances"]:
                yield own["appearance"]

    for appearance in appearances():
        assert appearance["held"]
        assert {k: appearance[k] for k in HIDDEN_WHILE_HELD} == empty
    # Nor through the counts around them.
    for counts in (
        get(client, "/api/overview")["evidence"],
        get(client, "/api/matches")["matches"][1]["evidence"],
        get(client, "/api/players/502")["evidence"],
    ):
        assert counts["states"] == {} and counts["held"] > 0
    profile = get(client, "/api/players/502")
    assert (profile["positions"], profile["recorded_seconds"]) == ({}, None)

    # A stored transcription releases that person's row in that match and nothing else.
    screen = {"screens": {"9000002": {"501": {"statistics": {"goals": 2}}, "502": {}}}}
    record_baseline(engine, settings, screen, clock.now)
    held = {a["player"]: a["held"] for a in get(client, "/api/matches/9000002")["appearances"]}
    assert held == {"adam": True, "Mia": True, "Zelda": False}
    record_baseline(engine, settings, {"screens": {"9000002": {"501": None}}}, clock.now)
    assert all(a["held"] for a in get(client, "/api/matches/9000002")["appearances"])


def test_matches_that_can_still_test_the_catalogue_are_held_by_default(
    browse, collector, ea, clock
):
    clock.now = DECLARED + timedelta(days=1)
    fresh, old = match(2), match(1)
    fresh["timestamp"] = int(DECLARED.timestamp()) + 60
    ea.responses[LEAGUE] = [fresh, old]
    collector.run()
    held = {
        match_id: {a["held"] for a in get(browse(), f"/api/matches/{match_id}")["appearances"]}
        for match_id in ("9000001", "9000002")
    }
    assert held == {"9000001": {False}, "9000002": {True}}


# --- Privacy -----------------------------------------------------------------------------


def everything(client):
    paths = ["/api/overview", "/api/matches", "/api/players", "/api/statistics"]
    paths += ["/api/roster", "/api/squad"]
    paths += [f"/api/matches/900000{n}" for n in (1, 2, 3)]
    paths += [f"/api/players/{n}" for n in ("501", "502", "503")]
    return {path: client.get(path).text for path in paths}


def test_a_withdrawn_player_appears_nowhere(browse, archive):
    client = browse(app_hidden_players=" 502, 999")
    pages = everything(client)
    assert not any("adam" in page or '"502"' in page for page in pages.values())
    get(client, "/api/players/502", 404)
    assert json.loads(pages["/api/matches/9000002"])["match"]["evidence"]["withdrawn"] == 1


@pytest.fixture
def play(collector, ea, engine, settings, clock):
    """Collect again a day later, after changes to the matches or the member list."""

    def collect(*matches, members=None):
        if matches:
            ea.responses[LEAGUE] = list(matches)
        if members:
            ea.responses["members/stats"] = {"members": [{"name": n} for n in members]}
        clock.now += timedelta(days=1)
        collector.run()
        classify_club(engine, configured_club(engine, settings), clock.now)

    return collect


def names(client):
    return [p["name"] for p in get(client, "/api/roster")["members"]]


@pytest.mark.parametrize("entry", ["New One", "new  one", " NEW ONE ", "\uff2eew One"])
def test_a_withdrawal_by_name_outlasts_the_first_match_and_a_rename(browse, archive, play, entry):
    client = browse(app_hidden_players=entry)
    play(members=["Zelda", "New One"])
    assert names(client) == ["Zelda"]
    # The first match gives them an ID, which used to bring the name back everywhere else.
    squad = {"501": player("Zelda"), "777": player("NEW ONE")}
    play(match(4, players=squad))
    # Then a new name, on the list before any match and in a match after it.
    squad["777"] = player("Other")
    play(match(5, players=squad), match(4, players=squad), members=["zelda", "Other"])
    for path, page in everything(client).items():
        assert not any(word in page for word in ("777", "Other")) and "new one" not in page.lower()
        assert "777" not in client.get(path).text
    get(client, "/api/players/777", 404)
    detail = get(client, "/api/matches/9000005")
    assert detail["match"]["evidence"]["withdrawn"] == 1 and detail["match"]["people"] is None
    assert get(client, "/api/overview")["evidence"]["withdrawn"] == 2


def test_a_withdrawal_by_id_covers_every_name_they_used(browse, archive, play):
    client = browse(app_hidden_players="502")
    for listed in ("ADAM", "adam ", "\uff21dam"):
        play(members=["Zelda", listed])
        assert names(client) == ["Zelda"]
    # EA corrects the match and the old name survives only in the replaced payload.
    renamed = {"501": player("Zelda"), "502": player("Fresh")}
    play(match(2, players=renamed), members=["adam", "Fresh", "Zelda"])
    assert names(client) == ["Zelda"]


def test_a_withdrawn_name_that_others_use_is_not_shown_for_anyone(browse, archive, play):
    play(match(4, players={"888": player("adam")}), members=["adam", "Zelda"])
    # By ID, the other adam keeps a page. The list cannot tell which adam it means.
    client = browse(app_hidden_players="502")
    assert names(client) == ["Zelda"]
    assert get(client, "/api/players/888")["player"]["name"] == "adam"
    # By name it may be either, so neither is shown.
    client = browse(app_hidden_players="Adam")
    assert names(client) == ["Zelda"]
    for ea_id in ("502", "888"):
        get(client, f"/api/players/{ea_id}", 404)


def test_a_name_that_could_be_two_people_links_to_neither(browse, archive, play):
    play(match(4, players={"888": player("ADAM")}), members=["adam", "Zelda", "Mia", "mia"])
    client = browse()
    squad = {(p["name"], p["id"]) for p in get(client, "/api/roster")["members"]}
    assert squad == {("adam", None), ("Zelda", "501"), ("Mia", None), ("mia", None)}
    assert {p["id"]: p["current_member"] for p in get(client, "/api/players")} == {
        "501": True, "502": None, "503": None, "888": None,
    }  # fmt: skip


def shirts(client):
    return {p["id"]: p["shirt"] for p in get(client, "/api/players") if p["shirt"] is not None}


def test_a_shirt_number_stays_with_the_person_and_never_with_a_reused_name(browse, archive, play):
    by_name, by_id = browse(app_shirt_numbers="Adam:9"), browse(app_shirt_numbers="502:9")
    play(members=["Zelda", "adam"])
    assert shirts(by_name) == shirts(by_id) == {"502": 9}
    # They change their name. The list still has the old one, so it may be someone else's by now.
    play(match(4, players={"502": player("Fresh")}))
    assert shirts(by_name) == {}
    assert shirts(by_id) == {"502": 9}
    assert [p["shirt"] for p in get(by_id, "/api/roster")["members"]] == [None, None]
    play(members=["Zelda", "Fresh"])
    assert shirts(by_name) == shirts(by_id) == {"502": 9}
    # Someone else takes the old name, first on the list and then in a match.
    play(members=["Zelda", "Fresh", "adam"])
    assert shirts(by_name) == {}
    play(match(5, players={"888": player("adam")}))
    for client, expected in ((by_name, {}), (by_id, {"502": 9})):
        assert shirts(client) == expected
        squad = {p["name"]: p["shirt"] for p in get(client, "/api/roster")["members"]}
        assert squad == {"adam": None, "Fresh": expected.get("502"), "Zelda": None}


@pytest.mark.parametrize("between", [["Zelda"], ["Zelda", "adam", "ADAM"]])
def test_a_returning_name_has_no_number_until_its_player_plays(
    browse, archive, play, clock, between
):
    play(members=["Zelda", "adam"])
    by_name = {"app_shirt_numbers": "adam:9, Zelda:1"}
    told, private = browse(app_informed_at=clock.now, **by_name), browse(**by_name)
    by_id = browse(app_informed_at=clock.now, app_shirt_numbers="502:9, 501:1")
    everyone = {"501": 1, "502": 9}
    assert shirts(told) == shirts(private) == shirts(by_id) == everyone
    play(members=between)
    play(members=["Zelda", "adam"])
    again = browse(app_informed_at=clock.now, **by_name)
    for client in (told, private, again):
        assert shirts(client) == {"501": 1}
        assert get(client, "/api/players/502")["player"]["shirt"] is None
    # Given to the ID it stays with their earlier matches, and does not reach the squad.
    assert shirts(by_id) == everyone
    for client in (told, private, again, by_id):
        squad = {p["name"]: p["shirt"] for p in get(client, "/api/roster")["members"]}
        assert squad == ({"Zelda": 1} if client in (told, by_id) else {"adam": None, "Zelda": 1})
    play(later(5, clock, {"502": player("adam")}), members=["Zelda", "adam"])
    assert shirts(private) == shirts(again) == everyone


@pytest.mark.parametrize("change", ["nothing", "totals", "teammate"])
def test_a_name_still_missing_after_its_player_played_returns_without_a_number(
    browse, archive, play, clock, ea, change
):
    play(members=["Zelda", "adam"])
    by_name = browse(app_informed_at=clock.now, app_shirt_numbers="adam:9, Zelda:1")
    by_id = browse(app_informed_at=clock.now, app_shirt_numbers="502:9, 501:1")
    play(members=["Zelda"])
    see_again(ea, play, change, later(5, clock, {"502": player("adam")}))
    # Nobody else has had the name so far.
    assert shirts(by_name) == shirts(by_id) == {"501": 1, "502": 9}
    play(members=["Zelda", "adam"])
    renewed = browse(app_informed_at=clock.now, app_shirt_numbers="adam:9, Zelda:1")
    assert shirts(by_name) == shirts(renewed) == {"501": 1}
    assert shirts(by_id) == {"501": 1, "502": 9}
    squad = {p["name"]: p["shirt"] for p in get(by_id, "/api/roster")["members"]}
    assert squad == {"Zelda": 1}
    play(later(6, clock, {"502": player("adam")}))
    for client in (by_name, by_id, renewed):
        assert shirts(client) == {"501": 1, "502": 9}
        squad = {p["name"]: p["shirt"] for p in get(client, "/api/roster")["members"]}
        assert squad == {"adam": 9, "Zelda": 1}


def test_a_number_given_to_an_old_name_survives_only_while_nobody_else_had_it(
    browse, archive, play, clock
):
    client = browse(app_shirt_numbers="adam:9")
    play(members=["Zelda", "adam"])
    play(later(5, clock, {"502": player("Fresh")}), members=["Zelda", "Fresh"])
    assert shirts(client) == {"502": 9}
    # Someone had the old name for one list. Nobody can say whom the number was meant for.
    play(members=["Zelda", "Fresh", "adam"])
    play(members=["Zelda", "Fresh"])
    assert shirts(client) == {}


def test_a_shared_name_a_withdrawal_and_a_contradiction_give_no_number(browse, archive, play):
    play(match(4, players={"888": player("ADAM")}), members=["adam", "Zelda", "Mia", "mia"])
    assert shirts(browse(app_shirt_numbers="adam:9, Mia:7, Zelda:1")) == {"501": 1}
    # An ID settles it.
    assert shirts(browse(app_shirt_numbers="adam:9, 888:5, Zelda:1, 501:4")) == {"501": 4, "888": 5}
    hidden = browse(app_shirt_numbers="501:1, 502:9", app_hidden_players="502")
    assert shirts(hidden) == {"501": 1}
    for twice in ("Zelda:1, zelda:2", "501:1,501:1"):
        with pytest.raises(ValueError, match="two numbers") as error:
            browse(app_shirt_numbers=twice)
        assert "elda" not in str(error.value)


def test_a_number_given_to_a_name_waits_until_the_name_means_one_person(
    browse, archive, play, clock
):
    numbers = "adam:9, Quill:7, 501:1"
    play(members=["Zelda", "adam", "Quill"])
    client = browse(app_informed_at=clock.now, app_shirt_numbers=numbers)
    assert shirts(client) == {"501": 1, "502": 9}
    # A newcomer takes a told name that has a number. Neither the number nor they appear.
    play(later(5, clock, {"777": player("Guest")}))
    play(later(6, clock, {"777": player("Quill")}))
    assert_unseen(client, "777", "Quill")
    assert shirts(client) == {"501": 1, "502": 9}
    # Two members were called adam for a while. The number may have been meant for either.
    play(members=["Zelda", "adam", "ADAM"])
    play(members=["Zelda", "adam"])
    assert shirts(client) == {"501": 1}
    # Telling everyone shows the newcomer. Which adam stayed is known once they play.
    told = browse(app_informed_at=clock.now, app_shirt_numbers=numbers)
    assert shirts(told) == {"501": 1, "777": 7}
    play(later(7, clock, {"502": player("adam")}))
    assert shirts(told) == {"501": 1, "502": 9, "777": 7}


def test_an_outdated_list_does_not_link_an_abandoned_name(browse, archive, play):
    play(members=["Zelda", "adam"])
    play(match(4, players={"502": player("Fresh")}))
    assert get(browse(), "/api/roster")["members"] == [
        {"name": "adam", "id": None, "shirt": None},
        {"name": "Zelda", "id": "501", "shirt": None},
    ]


def test_nobody_is_shown_before_they_were_told(browse, archive, play, clock):
    play(members=["Zelda", "adam", "Mia", "Waiting"])
    told = clock.now
    client = browse(app_informed_at=told)
    assert names(client) == ["adam", "Mia", "Waiting", "Zelda"]
    # One joins the list, one plays at once, and one who was told plays for the first time.
    late = match(
        4, players={"501": player("Zelda"), "777": player("Guest"), "778": player("Waiting")}
    )
    late["timestamp"] = int(clock.now.timestamp()) + 3600
    play(late, members=["Zelda", "adam", "Mia", "Waiting", "Newcomer"])
    assert names(client) == ["adam", "Mia", "Waiting", "Zelda"]
    pages = "".join(everything(client).values())
    assert not any(word in pages for word in ("Newcomer", "Guest", "777"))
    get(client, "/api/players/777", 404)
    assert get(client, "/api/players/778")["player"]["name"] == "Waiting"
    # After telling them, the owner moves the time forward.
    client = browse(app_informed_at=clock.now)
    assert "Newcomer" in names(client) and get(client, "/api/players/777")


def later(number, clock, players):
    """A match an hour from now. `play` collects a day from now."""
    return match(number, players=players) | {"timestamp": int(clock.now.timestamp()) + 3600}


def assert_unseen(client, ea_id, *words):
    """On no page, whether by ID or by name, and only counted where they played."""
    get(client, f"/api/players/{ea_id}", 404)
    for path, page in everything(client).items():
        assert f'"{ea_id}"' not in page, path
        assert not any(word.casefold() in page.casefold() for word in words), path


def test_a_newcomer_who_takes_an_informed_name_stays_hidden(browse, archive, play, clock):
    play(members=["Zelda", "adam", "Quill"])
    client = browse(app_informed_at=clock.now)
    play(later(5, clock, {"777": player("Guest")}), members=["Zelda", "adam", "Quill", "Guest"])
    assert_unseen(client, "777", "Guest")
    assert names(client) == ["adam", "Quill", "Zelda"]
    # Their next name is one that was told. That says nothing about them.
    play(later(6, clock, {"777": player("QUILL")}), members=["Zelda", "adam", "Quill"])
    assert_unseen(client, "777", "Guest", "Quill")
    assert names(client) == ["adam", "Zelda"]
    detail = get(client, "/api/matches/9000006")
    assert detail["appearances"] == [] and detail["match"]["people"] is None
    assert detail["match"]["evidence"]["withdrawn"] == 1
    # Even if EA corrects their first match, the replaced payload remembers.
    play(
        match(5, players={"777": player("Quill")})
        | {"timestamp": later(5, clock, {})["timestamp"] - 2 * 86400}
    )
    assert_unseen(client, "777", "Guest", "Quill")
    # Only the owner's confirmation releases them.
    told = browse(app_informed_at=clock.now)
    assert get(told, "/api/players/777")["player"]["name"].casefold() == "quill"
    assert "Quill" in names(told)


@pytest.mark.parametrize("when", ["at the notice", "with the first match", "afterwards"])
def test_a_name_that_two_members_share_proves_no_notice(browse, archive, play, clock, when):
    one, two = ["Zelda", "adam", "Quill"], ["Zelda", "adam", "Quill", "\uff31UILL"]
    play(members=two if when == "at the notice" else one)
    client = browse(app_informed_at=clock.now)
    play(
        later(5, clock, {"777": player("Quill")}),
        members=two if when == "with the first match" else one,
    )
    if when == "afterwards":
        assert get(client, "/api/players/777")  # Unique so far.
        play(members=two)
    assert_unseen(client, "777", "Quill", "\uff31UILL")
    assert names(client) == ["adam", "Zelda"]
    # One of the two leaves. Nobody can tell which, so nothing changes.
    play(members=one)
    assert_unseen(client, "777", "Quill")
    told = browse(app_informed_at=clock.now)
    assert get(told, "/api/players/777") and names(told) == ["adam", "Quill", "Zelda"]


def test_a_newcomer_who_shares_a_known_name_hides_it_from_the_list_only(
    browse, archive, play, clock
):
    play(members=["Zelda", "adam"])
    client = browse(app_informed_at=clock.now)
    unlisted = browse(app_informed_at=datetime(2026, 11, 30, 12, tzinfo=UTC))  # Before any list.
    play(members=["Zelda", "adam", "ADAM"])
    for site in (client, unlisted):
        assert names(site) == ["Zelda"]
        # Their own page rests on their ID and on matches from before the notice.
        page = get(site, "/api/players/502")["player"]
        assert (page["name"], page["current_member"]) == ("adam", None)


def test_a_name_that_was_given_up_or_left_the_list_is_not_covered(browse, archive, play, clock):
    play(members=["Zelda", "adam", "Quill"])
    client = browse(app_informed_at=clock.now)
    # adam is Fresh now and listed as such, so whoever is called adam next is somebody else.
    play(later(5, clock, {"502": player("Fresh")}), members=["Zelda", "adam", "Quill"])
    assert names(client) == ["adam", "Quill", "Zelda"]  # The list lags behind the match.
    play(members=["Zelda", "Fresh", "adam"])
    assert names(client) == ["Fresh", "Zelda"]
    # Quill left meanwhile. Someone of that name may be another person.
    play(later(6, clock, {"777": player("Quill")}), members=["Zelda", "Fresh", "Quill"])
    assert_unseen(client, "777", "Quill")


@pytest.mark.parametrize("then", ["leaves", "is renamed", "is corrected"])
def test_a_name_once_listed_next_to_its_last_player_is_somebody_else(
    browse, archive, play, clock, then
):
    play(members=["Zelda", "adam"])
    client = browse(app_informed_at=clock.now)
    game = later(5, clock, {"502": player("Fresh")})
    play(game, members=["Zelda", "adam"])
    assert linked(client) == {"adam": None, "Zelda": "501"}  # The list lags behind the match.
    play(members=["Zelda", "Fresh", "adam"])
    assert linked(client) == {"Fresh": "502", "Zelda": "501"}
    # Fresh is on the list no longer. That says nothing about who adam is.
    if then == "is renamed":
        play(later(6, clock, {"502": player("Nova")}))
    if then == "is corrected":
        play(game | {"players": later(5, clock, {"502": player("Nova")})["players"]})
    play(members=["Zelda", "adam"])
    assert linked(client) == {"Zelda": "501"}
    assert membership(client, "502") is False
    # Whoever is called adam now has been told since.
    assert linked(browse(app_informed_at=clock.now)) == {"adam": None, "Zelda": "501"}


@pytest.mark.parametrize("left", ["Fresh", "Nova"])
def test_a_name_two_players_had_in_one_match_waits_for_both(browse, archive, play, clock, left):
    both = {"502": player("adam"), "777": player("ADAM")}
    play(later(5, clock, both), members=["Zelda", "adam"])
    client = browse(app_informed_at=clock.now)
    assert linked(client) == {"adam": None, "Zelda": "501"}
    renamed = {"502": player("Fresh"), "777": player("Nova")}
    play(later(6, clock, renamed), members=["Zelda", "adam", "Fresh", "Nova"])
    assert linked(client) == {"Fresh": "502", "Nova": "777", "Zelda": "501"}
    play(members=["Zelda", "adam", left])
    assert linked(client) == {left: {"Fresh": "502", "Nova": "777"}[left], "Zelda": "501"}


@pytest.mark.parametrize("renamed, silent", [("502", "777"), ("777", "502")])
def test_a_tied_name_is_withheld_though_one_holder_never_played_again(
    browse, archive, play, clock, renamed, silent
):
    both = {"502": player("adam"), "777": player("ADAM")}
    play(later(5, clock, both), members=["Zelda", "adam"])
    client = browse(app_informed_at=clock.now)
    assert linked(client) == {"adam": None, "Zelda": "501"}
    # The other one's current name is still adam. That does not say whom the list means.
    play(later(6, clock, {renamed: player("Fresh")}), members=["Zelda", "ADAM", "Fresh"])
    assert linked(client) == {"Fresh": renamed, "Zelda": "501"}
    play(members=["Zelda", "ADAM"])
    assert linked(client) == {"Zelda": "501"}
    assert membership(client, silent) is None
    # Telling whoever is listed now settles it, and so does a match under the name.
    assert linked(browse(app_informed_at=clock.now)) == {"ADAM": None, "Zelda": "501"}
    play(later(7, clock, {silent: player("adam")}))
    assert linked(client) == {"ADAM": None, "Zelda": "501"}


def test_the_only_last_player_of_a_name_keeps_it_when_an_earlier_one_is_renamed(
    browse, archive, play, clock
):
    play(later(5, clock, {"502": player("adam")}), members=["Zelda", "adam"])
    play(later(6, clock, {"777": player("ADAM")}))
    client = browse(app_informed_at=clock.now)
    play(later(7, clock, {"502": player("Fresh")}), members=["Zelda", "adam", "Fresh"])
    assert linked(client) == {"adam": None, "Fresh": "502", "Zelda": "501"}
    play(members=["Zelda", "adam"])
    assert linked(client) == {"adam": None, "Zelda": "501"}


def test_a_later_player_of_a_name_is_not_mistaken_for_the_one_before(browse, archive, play, clock):
    play(later(5, clock, {"502": player("Fresh")}), members=["Zelda", "adam"])
    play(later(6, clock, {"888": player("adam")}), members=["Zelda", "Fresh", "adam"])
    client = browse(app_informed_at=clock.now)
    assert linked(client) == {"adam": None, "Fresh": "502", "Zelda": "501"}
    # 888 was the last adam. The list lags behind their new name, whatever Fresh does.
    play(later(7, clock, {"888": player("Bob")}))
    assert linked(client) == {"adam": None, "Fresh": "502", "Zelda": "501"}
    play(members=["Zelda", "adam"])
    assert linked(client) == {"adam": None, "Zelda": "501"}
    play(members=["Zelda", "adam", "Bob"])
    assert linked(client) == {"Bob": "888", "Zelda": "501"}


def linked(client):
    """IDs on the squad, the same at both of its addresses."""
    members = get(client, "/api/roster")["members"]
    assert get(client, "/api/squad") == members
    return {p["name"]: p["id"] for p in members}


def membership(client, ea_id):
    """What the player list and the profile say, which must not differ."""
    [listed] = [p for p in get(client, "/api/players") if p["id"] == ea_id]
    assert get(client, f"/api/players/{ea_id}")["player"] == listed
    return listed["current_member"]


@pytest.mark.parametrize("between", [["Zelda"], ["Zelda", "adam", "ADAM"]])
def test_whoever_returns_under_a_known_name_is_nobody_until_they_play(
    browse, archive, play, clock, between
):
    play(members=["Zelda", "adam"])
    before = clock.now
    told, private = browse(app_informed_at=before), browse()
    assert linked(told) == linked(private) == {"adam": "502", "Zelda": "501"}
    assert membership(told, "502") is membership(private, "502") is True
    play(members=between)
    # The name is gone, or two members have it.
    assert membership(told, "502") is (None if "adam" in between else False)
    for listed in ("adam", "\uff21DAM"):
        play(members=["Zelda", listed])
        assert linked(told) == {"Zelda": "501"}
        assert linked(private) == {listed: None, "Zelda": "501"}
        assert membership(told, "502") is membership(private, "502") is None
        assert membership(told, "501") is True
    # What they played is still theirs, by ID.
    assert get(told, "/api/players/502")["player"]["appearances"] == 2
    assert any(a["player_id"] == "502" for a in get(told, "/api/matches/9000002")["appearances"])
    # Having told everyone shows the name again. It does not say whose it is.
    again = browse(app_informed_at=clock.now)
    assert linked(again) == {listed: None, "Zelda": "501"} and membership(again, "502") is None
    # A match under that name does.
    play(later(5, clock, {"502": player("adam")}), members=["Zelda", "adam"])
    for client in (private, again):
        assert linked(client) == {"adam": "502", "Zelda": "501"}
        assert membership(client, "502") is True
    # Two members shared it after the first notice, which only a new notice settles.
    shared = "adam" in between
    assert linked(told) == ({} if shared else {"adam": "502"}) | {"Zelda": "501"}
    assert membership(told, "502") is (None if shared else True)


def test_a_rename_that_a_match_confirms_keeps_the_link(browse, archive, play, clock):
    play(members=["Zelda", "adam"])
    client = browse(app_informed_at=clock.now)
    # The match has the new name first, then the list, with another list in between.
    play(later(5, clock, {"502": player("Fresh")}))
    play(members=["Zelda", "adam", "Mia"])
    assert linked(client)["adam"] is None
    play(members=["Zelda", "Fresh"])
    assert linked(client) == {"Fresh": "502", "Zelda": "501"}
    assert membership(client, "502") is True
    # Someone else who was told takes the old name and plays. Both stay, and it links to neither.
    play(later(6, clock, {"502": player("Fresh"), "888": player("adam")}))
    play(members=["Zelda", "Fresh", "adam"])
    both = browse(app_informed_at=clock.now)
    assert linked(both) == {"adam": None, "Fresh": "502", "Zelda": "501"}
    assert (membership(both, "502"), membership(both, "888")) == (True, None)
    # Someone who was told, listed once and then plays for the first time.
    play(members=["Zelda", "Fresh", "Quill"])
    client = browse(app_informed_at=clock.now)
    play(later(7, clock, {"777": player("Quill")}))
    assert linked(client) == {"Fresh": "502", "Quill": "777", "Zelda": "501"}
    assert membership(client, "777") is True


def see_again(ea, play, change, *matches):
    """The same list of names without adam once more, as one EA response or another."""
    if change == "totals":
        members = ea.responses["members/stats"]["members"]
        ea.responses["members/stats"] = {"members": [m | {"goals": "3"} for m in members]}
    play(*matches, members=["Zelda", "Mia"] if change == "teammate" else None)


@pytest.mark.parametrize("change", ["nothing", "totals", "teammate"])
def test_a_name_still_missing_after_its_player_played_is_nobody_when_it_returns(
    browse, archive, play, clock, ea, change
):
    play(members=["Zelda", "adam"])
    told, private = browse(app_informed_at=clock.now), browse()
    play(members=["Zelda"])
    see_again(ea, play, change, later(5, clock, {"502": player("adam")}))
    assert "adam" not in linked(told) | linked(private)
    assert membership(told, "502") is membership(private, "502") is False
    teammates = {"Mia": "503"} if change == "teammate" else {}
    play(members=["Zelda", "adam", *teammates])
    renewed = browse(app_informed_at=clock.now)
    # A second look at the same list, or a teammate who comes or goes, says nothing about adam.
    for members in (None, ["Zelda", "adam", "Quill"], ["Zelda", "adam"]):
        assert "adam" not in linked(told)
        assert linked(private)["adam"] is linked(renewed)["adam"] is None
        assert {membership(c, "502") for c in (told, private, renewed)} == {None}
        assert linked(told)["Zelda"] == "501" and membership(told, "501") is True
        play(members=members)
    # All three matches are still theirs, and the next one settles it.
    assert get(told, "/api/players/502")["player"]["appearances"] == 3
    play(later(6, clock, {"502": player("adam")}))
    for client in (told, private, renewed):
        assert linked(client) == {"adam": "502", "Zelda": "501"}
        assert membership(client, "502") is True


@pytest.mark.parametrize("change", ["nothing", "totals"])
def test_a_list_that_is_slow_to_show_a_new_name_keeps_the_link(
    browse, archive, play, clock, ea, change
):
    play(members=["Zelda", "adam"])
    play(members=["Zelda"])
    # A first match and a rename, both under names that no list has had yet.
    see_again(ea, play, change, later(5, clock, {"502": player("Fresh"), "777": player("Quill")}))
    client = browse()
    assert membership(client, "502") is membership(client, "777") is False
    play(members=["Zelda", "Fresh", "Quill"])
    assert linked(client) == {"Fresh": "502", "Quill": "777", "Zelda": "501"}
    assert membership(client, "502") is membership(client, "777") is True


@pytest.mark.parametrize("change", ["nothing", "totals"])
def test_a_match_from_before_a_gap_settles_nothing_however_late_it_is_stored(
    browse, archive, play, clock, ea, change
):
    play(members=["Zelda", "adam"])
    client = browse(app_informed_at=clock.now)
    old = later(5, clock, {"502": player("adam")})
    play(members=["Zelda"])
    see_again(ea, play, change)
    play(members=["Zelda", "adam"])
    play(old)
    assert linked(client) == {"Zelda": "501"}
    assert membership(client, "502") is None
    assert get(client, "/api/players/502")["player"]["appearances"] == 3


@pytest.mark.parametrize("listed", ["NEW ONE", " new  one ", "\uff2eew\u3000One"])
def test_membership_and_link_agree_on_a_name_that_is_spelled_differently(
    browse, archive, play, clock, listed
):
    client = browse()
    play(later(5, clock, {"502": player("New One")}), members=["Zelda", listed])
    assert linked(client) == {listed: "502", "Zelda": "501"}
    assert membership(client, "502") is True
    play(members=["Zelda"])
    assert membership(client, "502") is False


def test_a_list_from_before_their_last_match_does_not_say_that_someone_left(
    browse, archive, play, clock, ea
):
    client = browse()
    play(members=["Zelda"])
    assert membership(client, "502") is False
    answer = ea.responses["members/stats"]
    ea.responses["members/stats"] = httpx.Response(503)
    play(later(5, clock, {"502": player("adam"), "777": player("Quill")}))
    # Both have played since. The list has not been seen since.
    assert membership(client, "502") is membership(client, "777") is None
    assert membership(client, "501") is True
    ea.responses["members/stats"] = answer
    play()
    assert membership(client, "502") is membership(client, "777") is False


def test_a_withdrawal_that_matches_nobody_is_logged_without_the_name(browse, archive, caplog):
    client = browse(app_hidden_players="502, Zeldaa")
    for _ in range(2):
        get(client, "/api/players")
    assert caplog.text.count("1 entries of APP_HIDDEN_PLAYERS match nobody") == 1
    assert "Zeldaa" not in caplog.text


def test_opposing_players_and_raw_payloads_are_never_sent(browse, archive):
    pages = "".join(everything(browse()).values())
    assert "Rival1" not in pages and '"901"' not in pages and OPPONENT_ID not in pages
    assert "vproattr" not in pages and "match_event_aggregate" not in pages


# --- Access ------------------------------------------------------------------------------


def test_only_this_computer_is_served(browse, archive):
    client = browse()
    assert server.HOST == "127.0.0.1"
    for host in ("evil.example", "192.168.1.5", "127.0.0.1.evil.example"):
        assert client.get("/api/overview", headers={"Host": host}).status_code == 400
    response = client.get("/api/overview", headers={"Origin": "https://evil.example"})
    assert response.status_code == 403
    assert not any(name.startswith("access-control") for name in response.headers)
    assert client.get("/api/overview", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert "default-src 'self'" in response.headers["content-security-policy"]
    assert response.headers["cache-control"] == "no-store"


def test_there_is_nothing_to_write_to(browse, archive):
    client = browse()
    for method in ("post", "put", "patch", "delete"):
        assert getattr(client, method)("/api/matches/9000001").status_code == 405
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_database_errors_reveal_nothing(browse, archive, monkeypatch):
    def fail(*_):
        raise OperationalError("select secret", {}, Exception("host db.internal"))

    monkeypatch.setattr(server.Archive, "players", fail)
    assert get(browse(), "/api/players", 503) == {"detail": "the database is unavailable"}


def test_an_unknown_club_is_explained(browse):
    assert get(browse(), "/api/overview", 404)["detail"] == "the club has not been collected yet"


def drop_role(owner, role):
    with owner.begin() as connection:
        # Hosts give no superuser, and others may only drop what belongs to roles they are in.
        connection.exec_driver_sql(f"grant {role} to current_user")
        connection.exec_driver_sql(f"drop owned by {role}")
        connection.exec_driver_sql(f"drop role {role}")


def test_the_reader_role_has_only_the_required_tables(databases, monkeypatch, capsys):
    owner = databases()
    config = Config(ROOT / "alembic.ini")
    config.attributes["engine"] = owner
    command.upgrade(config, "head")
    role = f"clubmetrics_reader_{uuid4().hex[:8]}"  # Roles are shared by all databases.
    script = (ROOT / "scripts/reader_role.sql").read_text(encoding="utf-8")
    password = f"Aa1-{token_hex(16)}"  # A different disposable password for each login.
    url = plain_url(owner.url.set(username=role, password=password))
    reader = make_engine(url)
    try:
        with owner.begin() as connection:
            connection.exec_driver_sql(script.replace("clubmetrics_reader", role))
            connection.exec_driver_sql(f"alter role {role} password '{password}'")
            connection.exec_driver_sql("create table added_later (id int)")
        require_reader(reader)
        config = AppSettings(_env_file=None, APP_DATABASE_URL=url, ea_club_id=CLUB_ID)
        client = TestClient(create_app(reader, config), base_url="http://127.0.0.1")
        get(client, "/api/overview", 404)
        with reader.connect() as connection:
            assert connection.scalar(text("select count(*) from matches")) == 0
            assert not connection.scalar(text("select has_table_privilege('added_later','SELECT')"))
            assert not connection.scalar(
                text("select has_table_privilege('opponent_snapshots','SELECT')")
            )
        with pytest.raises(DBAPIError, match="permission denied"), reader.begin() as connection:
            connection.execute(text("delete from matches"))

        # The command refuses the owner's role before it opens a port.
        with pytest.raises(PermissionError):
            require_reader(owner)
        monkeypatch.setattr(server.uvicorn, "run", lambda *_a, **_kw: pytest.fail("served"))
        settings = AppSettings(
            _env_file=None, APP_DATABASE_URL=plain_url(owner.url), ea_club_id=CLUB_ID
        )
        monkeypatch.setattr(cli, "AppSettings", lambda: settings)
        assert cli.main(["app"]) == 1
        assert "reader_role.sql" in capsys.readouterr().err
    finally:
        reader.dispose()
        drop_role(owner, role)


def test_the_connection_itself_is_read_only(database_url):
    engine = make_engine(plain_url(database_url), read_only=True)
    with pytest.raises(DBAPIError, match="read-only"), engine.begin() as connection:
        connection.execute(text("create table never (id int)"))
    engine.dispose()


def test_hold_includes_declaration_and_hides_participation_counts(collector, ea, clock, browse):
    clock.now = DECLARED + timedelta(minutes=30)
    ea.responses[LEAGUE] = [match(1) | {"timestamp": int(DECLARED.timestamp())}]
    collector.run()
    for client in (browse(), browse(app_hold_after=DECLARED + timedelta(days=1))):
        detail = get(client, "/api/matches/9000001")
        assert all(a["held"] for a in detail["appearances"])
        assert detail["match"]["people"] is None
        assert get(client, "/api/matches")["matches"][0]["people"] is None


def test_mismatched_screen_cannot_release_values(browse, archive, engine, settings, clock):
    client = browse(app_hold_after=datetime(2020, 1, 1, tzinfo=UTC))
    bad = {"player": "Wrong", "statistics": {"goals": 1}}
    record_baseline(engine, settings, {"screens": {"9000002": {"501": bad}}}, clock.now)
    assert all(a["held"] for a in get(client, "/api/matches/9000002")["appearances"])
    assert all(a["appearance"]["held"] for a in get(client, "/api/players/501")["appearances"])


def test_hidden_participation_is_not_revealed_by_difference(browse, archive):
    client = browse(app_hidden_players="502")
    assert get(client, "/api/matches/9000002")["match"]["people"] is None


def test_reader_rejects_column_writes_and_missing_grants(databases):
    owner = databases()
    config = Config(ROOT / "alembic.ini")
    config.attributes["engine"] = owner
    command.upgrade(config, "head")
    role = f"reader_{uuid4().hex[:8]}"
    password = f"Aa1-{token_hex(16)}"
    reader = make_engine(plain_url(owner.url.set(username=role, password=password)))
    try:
        with owner.begin() as conn:
            script = (ROOT / "scripts/reader_role.sql").read_text(encoding="utf-8")
            conn.exec_driver_sql(script.replace("clubmetrics_reader", role))
            conn.exec_driver_sql(f"alter role {role} password '{password}'")
        require_reader(reader)

        def rejects(grant, revoke):
            with owner.begin() as conn:
                conn.exec_driver_sql(grant)
            with pytest.raises(PermissionError):
                require_reader(reader)
            with owner.begin() as conn:
                conn.exec_driver_sql(revoke)
            require_reader(reader)

        if owner.dialect.server_version_info >= (17,):
            rejects(
                f"grant maintain on matches to {role}", f"revoke maintain on matches from {role}"
            )
        for access in ("select", "select (id)"):
            rejects(
                f"grant {access} on matches to {role} with grant option",
                f"revoke grant option for {access} on matches from {role}",
            )
        rejects(
            f"grant update (played_at) on matches to {role}",
            f"revoke update (played_at) on matches from {role}",
        )
        with owner.begin() as conn:
            conn.exec_driver_sql(f"revoke select on matches from {role}")
        with pytest.raises(PermissionError):
            require_reader(reader)
    finally:
        reader.dispose()
        drop_role(owner, role)


def test_people_to_hide_are_separated_by_commas():
    def configure(value):
        return AppSettings(
            _env_file=None,
            APP_DATABASE_URL="postgresql://reader@h/d",
            ea_club_id=CLUB_ID,
            app_hidden_players=value,
        )

    for wrong in ("501 502", "501; Some Name", "501\n502", "1, 2 3"):
        with pytest.raises(ValueError, match="commas") as failure:
            configure(wrong)
        assert "Some Name" not in str(failure.value)
    for right in ("", "501", " 501, Some Name ", "it's-me #1"):
        configure(right)


def test_reader_settings_are_separate_from_collection(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://owner@h/d")
    monkeypatch.delenv("APP_DATABASE_URL", raising=False)
    with pytest.raises(ValueError, match="APP_DATABASE_URL"):
        AppSettings(_env_file=None, ea_club_id=CLUB_ID)
    monkeypatch.setenv("APP_HIDDEN_PLAYERS", "501 502")
    assert Settings(_env_file=None, ea_club_id=CLUB_ID).ea_club_id == CLUB_ID
