"""Responsible, cache-aware access to the public MusicBrainz Web Service.

The client is deliberately small and dependency-light: it uses only ``requests``
and the standard library. Live requests require a meaningful, configured
User-Agent; the value is loaded from the environment or ``.env`` and is never
logged or written to generated artifacts.

Public API behaviour implemented here:

* JSON only (``fmt=json``) with an explicit ``Accept`` header.
* At most one network request per second per client, with a default 1.1 s
  interval to stay strictly below the published limit. The throttle is applied
  before **every actual HTTP request**, including each redirect hop.
* Manual, bounded redirect handling so redirect hops are counted and throttled.
* Timeouts, bounded exponential backoff and ``Retry-After`` support.
* Persistent, content-addressed response cache under a Git-ignored directory.
* Cache hits never touch the network and never consume throttling time.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urljoin

import requests

BASE_URL = "https://musicbrainz.org/ws/2"
CACHE_SCHEMA_VERSION = 1
DEFAULT_MIN_INTERVAL_SECONDS = 1.1
DEFAULT_TIMEOUT_SECONDS = (5.0, 15.0)
DEFAULT_MAX_ATTEMPTS = 4
DEFAULT_MAX_REDIRECTS = 5
DEFAULT_BACKOFF_BASE_SECONDS = 1.0
DEFAULT_MAX_BACKOFF_SECONDS = 30.0
REDIRECT_STATUS_CODES = {301, 302, 303, 307, 308}
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
USER_AGENT_ENV_VAR = "MUSICBRAINZ_USER_AGENT"


class MusicBrainzError(RuntimeError):
    """Base class for client failures."""


class MusicBrainzContactError(MusicBrainzError):
    """Raised when no compliant User-Agent contact is configured."""


class MusicBrainzRateLimitError(MusicBrainzError):
    """Raised when a throttled response persists after bounded retries."""


class MusicBrainzResponseError(MusicBrainzError):
    """Raised for malformed or non-retryable API responses."""


@dataclass(frozen=True)
class ApiResult:
    """One API call outcome, including cache and retry accounting."""

    payload: Any | None
    cache_hit: bool
    attempts: int
    network_requests: int
    redirected: bool
    status_code: int | None
    retry_after_seconds: float | None = None
    redirect_count: int = 0


@dataclass(frozen=True)
class CacheEntry:
    """A cached JSON payload with its observed redirect metadata."""

    payload: Any
    redirected: bool
    redirect_count: int


def validate_user_agent(value: str | None) -> str:
    """Validate a User-Agent without exposing its contact details in errors."""
    if not value:
        raise MusicBrainzContactError(
            "No MusicBrainz User-Agent is configured; set MUSICBRAINZ_USER_AGENT "
            "to 'MusicMatchAI/<version> (real contact)' before live requests."
        )
    candidate = value.strip()
    placeholder_tokens = ("REPLACE_WITH_CONTACT", "CHANGE_ME", "example.com", "your-email")
    if any(token.lower() in candidate.lower() for token in placeholder_tokens):
        raise MusicBrainzContactError(
            "The configured MusicBrainz User-Agent still contains a placeholder; "
            "replace it with a real contact before live requests."
        )
    if not candidate.startswith("MusicMatchAI/"):
        raise MusicBrainzContactError(
            "The MusicBrainz User-Agent must start with 'MusicMatchAI/<version>'."
        )
    if "(" not in candidate or ")" not in candidate or len(candidate) > 200:
        raise MusicBrainzContactError(
            "The MusicBrainz User-Agent must be 'MusicMatchAI/<version> (contact)' "
            "and no longer than 200 characters."
        )
    return candidate


def load_user_agent(
    env_path: Path | None = None,
    environ: dict[str, str] | None = None,
) -> str:
    """Load and validate the User-Agent from the environment or a local ``.env``.

    The returned string is intended for an HTTP header only. Callers must not
    print, log or persist it.
    """
    env = os.environ if environ is None else environ
    value = env.get(USER_AGENT_ENV_VAR)
    if not value and env_path is not None and Path(env_path).exists():
        for raw in Path(env_path).read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, candidate = line.split("=", 1)
            if key.strip() == USER_AGENT_ENV_VAR:
                value = candidate.strip().strip("'").strip('"')
                break
    return validate_user_agent(value)


def _cache_file(cache_dir: Path, url: str) -> Path:
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return cache_dir / f"{digest}.json"


def _read_cache(path: Path, expected_url: str) -> CacheEntry | None:
    if not path.exists():
        return None
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (
        record.get("schema_version") != CACHE_SCHEMA_VERSION
        or record.get("url") != expected_url
        or "payload" not in record
    ):
        return None
    redirect_count = int(record.get("redirect_count") or 0)
    return CacheEntry(
        payload=record["payload"],
        redirected=bool(record.get("redirected", redirect_count > 0)),
        redirect_count=redirect_count,
    )


def _write_cache(path: Path, url: str, payload: Any, redirect_count: int = 0) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "schema_version": CACHE_SCHEMA_VERSION,
        "url": url,
        "fetched_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "payload": payload,
        "redirected": redirect_count > 0,
        "redirect_count": redirect_count,
    }
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def _retry_after_seconds(response: requests.Response) -> float | None:
    raw = response.headers.get("Retry-After")
    if not raw:
        return None
    raw = raw.strip()
    try:
        return max(0.0, float(raw))
    except ValueError:
        pass
    try:
        when = parsedate_to_datetime(raw)
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None


class MusicBrainzClient:
    """A throttled, cached JSON client for the MusicBrainz Web Service."""

    def __init__(
        self,
        user_agent: str,
        cache_dir: Path | str,
        *,
        min_interval_seconds: float = DEFAULT_MIN_INTERVAL_SECONDS,
        timeout: float | tuple[float, float] = DEFAULT_TIMEOUT_SECONDS,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
        max_redirects: int = DEFAULT_MAX_REDIRECTS,
        backoff_base_seconds: float = DEFAULT_BACKOFF_BASE_SECONDS,
        max_backoff_seconds: float = DEFAULT_MAX_BACKOFF_SECONDS,
        session: requests.Session | None = None,
        sleep_func: Callable[[float], None] = time.sleep,
        monotonic_func: Callable[[], float] = time.monotonic,
    ) -> None:
        self.user_agent = validate_user_agent(user_agent)
        self.cache_dir = Path(cache_dir)
        self.min_interval_seconds = float(min_interval_seconds)
        if self.min_interval_seconds < 0:
            raise ValueError("min_interval_seconds cannot be negative")
        self.timeout = timeout
        self.max_attempts = int(max_attempts)
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self.max_redirects = int(max_redirects)
        if self.max_redirects < 0:
            raise ValueError("max_redirects cannot be negative")
        self.backoff_base_seconds = float(backoff_base_seconds)
        self.max_backoff_seconds = float(max_backoff_seconds)
        self.session = session or requests.Session()
        self._sleep = sleep_func
        self._monotonic = monotonic_func
        self._last_request_at: float | None = None
        self.network_requests = 0
        self.cache_hits = 0
        self.throttle_calls = 0
        self.redirect_hops = 0
        self.retry_waits_seconds = 0.0

    def _headers(self) -> dict[str, str]:
        return {
            "User-Agent": self.user_agent,
            "Accept": "application/json",
        }

    def _throttle(self) -> None:
        self.throttle_calls += 1
        if self._last_request_at is None:
            self._last_request_at = self._monotonic()
            return
        elapsed = self._monotonic() - self._last_request_at
        remaining = self.min_interval_seconds - elapsed
        if remaining > 0:
            self._sleep(remaining)
        self._last_request_at = self._monotonic()

    @staticmethod
    def _prepare_url(path: str, params: list[tuple[str, str]]) -> str:
        request = requests.Request("GET", f"{BASE_URL}/{path.lstrip('/')}", params=params)
        return request.prepare().url

    def _backoff_delay(self, attempt: int) -> float:
        return min(
            self.backoff_base_seconds * (2 ** (attempt - 1)),
            self.max_backoff_seconds,
        )

    def get_json(
        self,
        path: str,
        params: list[tuple[str, str]] | None = None,
    ) -> ApiResult:
        """Fetch a JSON document, using the persistent cache when possible."""
        query = list(params or [])
        if not any(key == "fmt" for key, _ in query):
            query.append(("fmt", "json"))
        url = self._prepare_url(path, query)
        cache_path = _cache_file(self.cache_dir, url)

        cached = _read_cache(cache_path, url)
        if cached is not None:
            self.cache_hits += 1
            return ApiResult(
                payload=cached.payload,
                cache_hit=True,
                attempts=0,
                network_requests=0,
                redirected=cached.redirected,
                status_code=200,
                redirect_count=cached.redirect_count,
            )

        attempts = 0
        network_requests = 0
        for attempt in range(1, self.max_attempts + 1):
            attempts = attempt
            current_url = url
            attempt_redirects = 0
            retry_chain = False

            while True:
                # Every wire request, including a redirect hop, is throttled here.
                self._throttle()
                network_requests += 1
                self.network_requests += 1
                try:
                    response = self.session.get(
                        current_url,
                        headers=self._headers(),
                        timeout=self.timeout,
                        allow_redirects=False,
                    )
                except requests.RequestException:
                    if attempt == self.max_attempts:
                        raise
                    delay = self._backoff_delay(attempt)
                    self.retry_waits_seconds += delay
                    self._sleep(delay)
                    retry_chain = True
                    break

                status = int(response.status_code)
                if status in REDIRECT_STATUS_CODES:
                    location = response.headers.get("Location")
                    if not location:
                        raise MusicBrainzResponseError(
                            "MusicBrainz returned a redirect without a Location header"
                        )
                    attempt_redirects += 1
                    self.redirect_hops += 1
                    if attempt_redirects > self.max_redirects:
                        raise MusicBrainzResponseError(
                            "MusicBrainz exceeded the configured redirect limit"
                        )
                    current_url = urljoin(current_url, location)
                    continue

                if status == 200:
                    try:
                        payload = response.json()
                    except ValueError as exc:
                        raise MusicBrainzResponseError(
                            "MusicBrainz returned non-JSON content for a JSON request"
                        ) from exc
                    _write_cache(cache_path, url, payload, attempt_redirects)
                    return ApiResult(
                        payload=payload,
                        cache_hit=False,
                        attempts=attempts,
                        network_requests=network_requests,
                        redirected=attempt_redirects > 0,
                        status_code=status,
                        redirect_count=attempt_redirects,
                    )

                if status == 404:
                    return ApiResult(
                        payload=None,
                        cache_hit=False,
                        attempts=attempts,
                        network_requests=network_requests,
                        redirected=attempt_redirects > 0,
                        status_code=status,
                        redirect_count=attempt_redirects,
                    )

                if status in RETRYABLE_STATUS_CODES:
                    if attempt == self.max_attempts:
                        raise MusicBrainzRateLimitError(
                            f"MusicBrainz rate-limited the request after {attempts} attempts"
                        )
                    retry_after = _retry_after_seconds(response)
                    delay = (
                        retry_after
                        if retry_after is not None
                        else self._backoff_delay(attempt)
                    )
                    self.retry_waits_seconds += delay
                    self._sleep(delay)
                    retry_chain = True
                    break

                raise MusicBrainzResponseError(
                    f"Unexpected MusicBrainz HTTP status: {status}"
                )

            if not retry_chain:
                break

        raise MusicBrainzError("MusicBrainz request loop exited unexpectedly")

    def lookup_recording(
        self, mbid: str, inc: str = "artist-credits+genres+tags"
    ) -> ApiResult:
        """Look up one recording by its MBID."""
        return self.get_json(f"recording/{mbid}", [("inc", inc)])

    def search_recordings(self, query: str, limit: int = 5) -> ApiResult:
        """Search recordings by a MusicBrainz Lucene-style query string."""
        return self.get_json("recording", [("query", query), ("limit", str(limit))])
