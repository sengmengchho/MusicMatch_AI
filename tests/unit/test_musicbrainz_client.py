"""Deterministic mocked tests for the MusicBrainz client. No live requests."""

from __future__ import annotations

from pathlib import Path

import pytest
import requests

from ml.data_collection import musicbrainz_client as mb

TEST_UA = "MusicMatchAI/0.1 (test-contact@example.org)"


class FakeResponse:
    def __init__(
        self,
        status_code: int,
        payload: object | None = None,
        *,
        headers: dict[str, str] | None = None,
        location: str | None = None,
        json_error: bool = False,
    ) -> None:
        self.status_code = status_code
        self._payload = payload
        self.headers = headers or {}
        if location:
            self.headers["Location"] = location
        self._json_error = json_error

    def json(self) -> object:
        if self._json_error:
            raise ValueError("not json")
        return self._payload


class FakeSession:
    def __init__(self, outcomes: list[object]) -> None:
        self.outcomes = list(outcomes)
        self.calls: list[dict[str, object]] = []

    def get(self, url: str, **kwargs: object) -> FakeResponse:
        self.calls.append({"url": url, **kwargs})
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def make_client(
    tmp_path: Path,
    outcomes: list[object],
    *,
    min_interval: float = 0.0,
    max_attempts: int = 3,
    sleeps: list[float] | None = None,
    clock: list[float] | None = None,
) -> tuple[mb.MusicBrainzClient, FakeSession]:
    session = FakeSession(outcomes)
    sleeps = sleeps if sleeps is not None else []
    clock = clock if clock is not None else [0.0]

    def sleeper(seconds: float) -> None:
        sleeps.append(seconds)
        clock[0] += seconds

    client = mb.MusicBrainzClient(
        TEST_UA,
        tmp_path / "cache",
        min_interval_seconds=min_interval,
        max_attempts=max_attempts,
        session=session,  # type: ignore[arg-type]
        sleep_func=sleeper,
        monotonic_func=lambda: clock[0],
    )
    return client, session


def test_validate_user_agent_rejects_placeholders_without_leaking_value() -> None:
    with pytest.raises(mb.MusicBrainzContactError) as excinfo:
        mb.validate_user_agent("MusicMatchAI/0.1 (REPLACE_WITH_CONTACT)")
    message = str(excinfo.value)
    assert "REPLACE_WITH_CONTACT" not in message
    assert "placeholder" in message
    assert mb.validate_user_agent(TEST_UA) == TEST_UA


def test_load_user_agent_prefers_environment_over_dotenv(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "MUSICBRAINZ_USER_AGENT=MusicMatchAI/0.1 (file-contact@example.org)\n",
        encoding="utf-8",
    )
    environ = {"MUSICBRAINZ_USER_AGENT": TEST_UA}
    assert mb.load_user_agent(env_file, environ) == TEST_UA


def test_cache_is_persistent_across_clients(tmp_path: Path) -> None:
    payload = {"id": "abc", "title": "Song"}
    first, session_one = make_client(tmp_path, [FakeResponse(200, payload)])
    result_one = first.get_json("recording/abc")
    assert result_one.cache_hit is False
    assert result_one.payload == payload

    second, session_two = make_client(tmp_path, [])
    result_two = second.get_json("recording/abc")
    assert result_two.cache_hit is True
    assert result_two.payload == payload
    assert len(session_two.calls) == 0
    assert second.network_requests == 0


def test_throttle_waits_at_least_configured_interval(tmp_path: Path) -> None:
    sleeps: list[float] = []
    clock = [0.0]
    client, _ = make_client(
        tmp_path,
        [FakeResponse(200, {"id": "a"}), FakeResponse(200, {"id": "b"})],
        min_interval=2.0,
        sleeps=sleeps,
        clock=clock,
    )
    client.get_json("recording/a")
    client.get_json("recording/b")
    assert sleeps == pytest.approx([2.0])


def test_retry_after_header_is_respected(tmp_path: Path) -> None:
    sleeps: list[float] = []
    client, session = make_client(
        tmp_path,
        [
            FakeResponse(503, headers={"Retry-After": "3"}),
            FakeResponse(200, {"ok": True}),
        ],
        sleeps=sleeps,
    )
    result = client.get_json("recording/abc")
    assert result.payload == {"ok": True}
    assert result.attempts == 2
    assert sleeps == pytest.approx([3.0])
    assert client.retry_waits_seconds == 3.0
    assert len(session.calls) == 2


def test_network_failure_uses_bounded_backoff_then_succeeds(tmp_path: Path) -> None:
    sleeps: list[float] = []
    client, _ = make_client(
        tmp_path,
        [requests.ConnectionError("offline"), FakeResponse(200, {"ok": True})],
        sleeps=sleeps,
    )
    result = client.get_json("recording/abc")
    assert result.payload == {"ok": True}
    assert result.attempts == 2
    assert sleeps == pytest.approx([1.0])


def test_rate_limit_exhausts_bounded_attempts(tmp_path: Path) -> None:
    client, session = make_client(
        tmp_path,
        [FakeResponse(503) for _ in range(3)],
        max_attempts=3,
    )
    with pytest.raises(mb.MusicBrainzRateLimitError):
        client.get_json("recording/abc")
    assert len(session.calls) == 3


def test_redirect_is_recorded_counted_throttled_and_cached(tmp_path: Path) -> None:
    target = "https://musicbrainz.org/ws/2/recording/abc?inc=tags&fmt=json"
    outcomes = [
        FakeResponse(302, location=target),
        FakeResponse(200, {"id": "abc"}),
    ]
    client, session = make_client(tmp_path, outcomes)
    result = client.get_json("recording/abc", [("inc", "tags")])
    assert result.redirected is True
    assert result.redirect_count == 1
    assert result.network_requests == 2
    assert session.calls[0]["allow_redirects"] is False
    assert session.calls[1]["url"] == target
    assert client.network_requests == 2
    assert client.redirect_hops == 1
    assert client.throttle_calls == client.network_requests
    assert "fmt=json" in session.calls[0]["url"]
    assert "inc=tags" in session.calls[0]["url"]

    replay, replay_session = make_client(tmp_path, [])
    cached = replay.get_json("recording/abc", [("inc", "tags")])
    assert cached.cache_hit is True
    assert cached.redirected is True
    assert cached.redirect_count == 1
    assert len(replay_session.calls) == 0


def test_throttle_applies_to_every_redirect_hop(tmp_path: Path) -> None:
    sleeps: list[float] = []
    clock = [0.0]
    target = "https://musicbrainz.org/ws/2/recording/abc?fmt=json"
    client, session = make_client(
        tmp_path,
        [FakeResponse(307, location=target), FakeResponse(200, {"id": "abc"})],
        min_interval=2.0,
        sleeps=sleeps,
        clock=clock,
    )
    result = client.get_json("recording/abc")
    assert result.network_requests == 2
    assert sleeps == pytest.approx([2.0])
    assert client.throttle_calls == len(session.calls) == 2


def test_not_found_is_reported_and_not_cached(tmp_path: Path) -> None:
    client, session = make_client(tmp_path, [FakeResponse(404), FakeResponse(404)])
    first = client.get_json("recording/missing")
    second = client.get_json("recording/missing")
    assert first.payload is None and second.payload is None
    assert len(session.calls) == 2


def test_non_json_response_is_rejected(tmp_path: Path) -> None:
    client, _ = make_client(tmp_path, [FakeResponse(200, json_error=True)])
    with pytest.raises(mb.MusicBrainzResponseError):
        client.get_json("recording/abc")


def test_request_uses_configured_headers_and_timeout(tmp_path: Path) -> None:
    client, session = make_client(
        tmp_path, [FakeResponse(200, {"ok": True})], min_interval=0.0
    )
    client.get_json("recording/abc")
    call = session.calls[0]
    assert call["headers"]["User-Agent"] == TEST_UA  # type: ignore[index]
    assert call["headers"]["Accept"] == "application/json"  # type: ignore[index]
    assert call["timeout"] == mb.DEFAULT_TIMEOUT_SECONDS
    assert call["allow_redirects"] is False


def test_lookup_and_search_helpers_add_expected_parameters(tmp_path: Path) -> None:
    client, session = make_client(
        tmp_path,
        [FakeResponse(200, {}), FakeResponse(200, {"recordings": []})],
    )
    client.lookup_recording("abc")
    client.search_recordings('artist:"A" AND recording:"B"', limit=5)
    lookup_url = str(session.calls[0]["url"])
    search_url = str(session.calls[1]["url"])
    assert "inc=artist-credits" in lookup_url
    assert "query=artist%3A%22A%22+AND+recording%3A%22B%22" in search_url
    assert "limit=5" in search_url


def test_api_result_is_available_for_mocked_missing_metadata(tmp_path: Path) -> None:
    client, _ = make_client(tmp_path, [FakeResponse(200, {"title": "Only title"})])
    result = client.lookup_recording("abc")
    assert result.payload == {"title": "Only title"}
