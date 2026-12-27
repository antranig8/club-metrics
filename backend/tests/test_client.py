from datetime import UTC, datetime, timedelta
from email.utils import format_datetime

import httpx
import pytest
from app.ea.client import (
    EABlockedError,
    EAClient,
    EARequestError,
    EASchemaError,
    EAUnavailableError,
    parse_retry_after,
)


def make_client(*replies):
    """A client that receives `replies` in order. Returns it, its requests and its sleeps."""
    queue, requests, sleeps = list(replies), [], []

    def handle(request):
        requests.append(request)
        reply = queue.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    client = EAClient("common-gen5", transport=httpx.MockTransport(handle), sleep=sleeps.append)
    return client, requests, sleeps


OK = httpx.Response(200, json=[])


def test_request_is_well_formed_and_honestly_identified():
    client, requests, _ = make_client(OK)
    assert client.matches("1001", "leagueMatch") == []
    assert str(requests[0].url) == (
        "https://proclubs.ea.com/api/fc/clubs/matches"
        "?platform=common-gen5&clubIds=1001&matchType=leagueMatch&maxResultCount=10"
    )
    assert requests[0].headers["User-Agent"].startswith("club-metrics/")


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ReadTimeout("slow"),
        httpx.RemoteProtocolError("dropped"),
        httpx.Response(500),
        httpx.Response(503),
        httpx.Response(429),
    ],
)
def test_transient_failures_are_retried(failure):
    client, requests, sleeps = make_client(failure, OK)
    assert client.matches("1001", "leagueMatch") == []
    assert len(requests) == 2
    assert 0.5 <= sleeps[0] <= 1.0


def test_retries_are_bounded_and_back_off():
    client, requests, sleeps = make_client(*[httpx.Response(502)] * 5)
    with pytest.raises(EAUnavailableError) as caught:
        client.matches("1001", "leagueMatch")
    assert (len(requests), caught.value.attempts, caught.value.status_code) == (3, 3, 502)
    assert 0.5 <= sleeps[0] <= 1.0 <= sleeps[1] <= 2.0


def test_retry_after_is_honored():
    client, _, sleeps = make_client(httpx.Response(429, headers={"Retry-After": "7"}), OK)
    client.matches("1001", "leagueMatch")
    assert sleeps == [7.0]


def test_long_retry_after_is_left_to_the_worker():
    client, requests, sleeps = make_client(httpx.Response(429, headers={"Retry-After": "900"}))
    with pytest.raises(EABlockedError) as caught:
        client.matches("1001", "leagueMatch")
    assert (caught.value.retry_after, len(requests), sleeps) == (900, 1, [])


def test_persistent_rate_limiting_counts_as_blocked():
    client, _, _ = make_client(*[httpx.Response(429)] * 3)
    with pytest.raises(EABlockedError):
        client.matches("1001", "leagueMatch")


@pytest.mark.parametrize("status", [401, 403])
def test_refusals_are_not_retried(status):
    client, requests, _ = make_client(httpx.Response(status, text="<H1>Access Denied</H1>"))
    with pytest.raises(EABlockedError):
        client.matches("1001", "leagueMatch")
    assert len(requests) == 1


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(400, text="Invalid query parameter: matchType"),
        # What EA really sends for an unknown club.
        httpx.Response(500, text='{"error": {"errorname": "CLUBS_ERR_INVALID_CLUB_ID"}}'),
    ],
)
def test_rejected_requests_are_not_retried(response):
    client, requests, _ = make_client(response)
    with pytest.raises(EARequestError):
        client.club_info("1001")
    assert len(requests) == 1


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="<html>maintenance</html>"),
        httpx.Response(200, text="null"),
        httpx.Response(200, json={"error": "x"}),
    ],
)
def test_unexpected_shapes_are_errors_not_empty_results(response):
    client, _, _ = make_client(response)
    with pytest.raises(EASchemaError):
        client.matches("1001", "leagueMatch")


def test_empty_member_list_is_an_error():
    client, _, _ = make_client(httpx.Response(200, json={"members": []}))
    with pytest.raises(EASchemaError):
        client.member_stats("1001")


def test_malformed_search_entries_are_not_reported_as_no_match():
    client, _, _ = make_client(httpx.Response(200, json=[None]))
    with pytest.raises(EASchemaError):
        client.search_clubs("Same")


def test_season_entry_picks_the_club_by_id_not_name():
    entries = [{"clubId": "1", "clubName": "Same"}, {"clubId": "2", "clubName": "Same"}]
    client, _, _ = make_client(httpx.Response(200, json=entries), OK)
    assert client.season_entry("2", "Same") == entries[1]
    assert client.season_entry("2", "Same") is None


def test_parse_retry_after():
    assert parse_retry_after(None) is None
    assert parse_retry_after("soon") is None
    assert parse_retry_after("12") == 12
    future = format_datetime(datetime.now(UTC) + timedelta(seconds=60), usegmt=True)
    assert 55 <= parse_retry_after(future) <= 60
    assert parse_retry_after("Wed, 21 Oct 2015 07:28:00 GMT") == 0
