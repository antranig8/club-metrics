"""Opt-in check of the real EA API: set EA_LIVE_CLUB_ID to run it. Read-only, no database."""

import os

import pytest
from app.ea.client import MATCH_TYPES, EAClient
from app.ea.parsing import parse_match

CLUB_ID = os.environ.get("EA_LIVE_CLUB_ID", "")
pytestmark = pytest.mark.skipif(not CLUB_ID, reason="EA_LIVE_CLUB_ID is not set")


def test_live_responses_match_our_assumptions():
    client = EAClient(os.environ.get("EA_PLATFORM", "common-gen5"))
    try:
        assert client.club_info(CLUB_ID)["name"]
        assert client.overall_stats(CLUB_ID)["gamesPlayed"]
        assert client.member_stats(CLUB_ID)["members"]
        assert client.member_career_stats(CLUB_ID)["members"]
        client.playoff_achievements(CLUB_ID)
        matches = [m for kind in MATCH_TYPES for m in client.matches(CLUB_ID, kind)]
    finally:
        client.close()
    assert matches, "choose a club that has played recently"
    warnings = [w for m in matches for w in parse_match(m, CLUB_ID).warnings]
    assert warnings == []
