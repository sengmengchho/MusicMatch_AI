"""Step 2.6 MusicBrainz metadata pilot.

This module samples recording MBIDs and blank-MBID artist/track pairs from the
read-only Last.fm event file, calls MusicBrainz through the responsible client,
and writes a machine-readable coverage report. It never writes back to raw data,
never permanently assigns an MBID to a provisional item, and never emits the
configured User-Agent contact.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import random
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from ml.data_collection.musicbrainz_client import (
    DEFAULT_MAX_ATTEMPTS,
    DEFAULT_MIN_INTERVAL_SECONDS,
    DEFAULT_TIMEOUT_SECONDS,
    MusicBrainzClient,
    load_user_agent,
)
from ml.data_collection.verify_dataset import EVENT_COLUMNS, EVENT_FILENAME, validate_output_path

SCHEMA_VERSION = "1.2.0"
SCRIPT_VERSION = "1.2.0"
SEED = 42
SAMPLE_PER_STRATUM = 100
MISSING_PAIR_SAMPLE_SIZE = 30
HIGH_CONFIDENCE_MIN_SCORE = 80.0
POPULAR_FRACTION = 0.01
MEDIUM_FRACTION = 0.09
EXPECTED_EVENT_SHA256 = "529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a"
ATTRIBUTION = (
    "Metadata source: MusicBrainz (https://musicbrainz.org). Core database data is "
    "CC0; supplementary data including tags/genres is CC BY-NC-SA 3.0. This "
    "non-commercial pilot credits MusicBrainz and keeps enriched data separate."
)


class MetadataPilotError(RuntimeError):
    """Raised when the pilot cannot produce a trustworthy report."""


@dataclass
class ScanResult:
    """Read-only aggregate counts from one streaming pass."""

    total_records: int
    valid_records: int
    malformed_records: int
    nonblank_track_events: int
    blank_track_events: int
    eligible_missing_events: int
    track_counts: dict[str, int]
    missing_pairs: dict[tuple[str, str], int]


@dataclass
class Stratum:
    """One frequency stratum used for reproducible MBID sampling."""

    name: str
    definition: str
    denominator: int
    members: list[tuple[str, int, int]]  # (mbid, event_count, overall_rank)


def sha256_file(path: Path) -> str:
    """Return the SHA-256 of a file without modifying it."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def scan_event_file(path: Path) -> ScanResult:
    """Count track MBIDs and blank-MBID pairs in one read-only streaming pass."""
    track_counts: dict[str, int] = {}
    missing_pairs: dict[tuple[str, str], int] = {}
    total = valid = malformed = 0
    nonblank_track_events = blank_track_events = eligible_missing_events = 0

    with path.open("rb") as handle:
        for raw_line in handle:
            total += 1
            try:
                fields = raw_line.rstrip(b"\r\n").decode("utf-8").split("\t")
            except UnicodeDecodeError:
                malformed += 1
                continue
            if len(fields) != len(EVENT_COLUMNS):
                malformed += 1
                continue
            valid += 1
            _user, _timestamp, _artist_mbid, artist_name, track_mbid, track_name = fields

            mbid = track_mbid.strip()
            if mbid:
                nonblank_track_events += 1
                track_counts[mbid] = track_counts.get(mbid, 0) + 1
                continue

            blank_track_events += 1
            artist = artist_name.strip()
            track = track_name.strip()
            if artist and track:
                eligible_missing_events += 1
                key = (artist, track)
                missing_pairs[key] = missing_pairs.get(key, 0) + 1

    return ScanResult(
        total_records=total,
        valid_records=valid,
        malformed_records=malformed,
        nonblank_track_events=nonblank_track_events,
        blank_track_events=blank_track_events,
        eligible_missing_events=eligible_missing_events,
        track_counts=track_counts,
        missing_pairs=missing_pairs,
    )


def build_strata(track_counts: dict[str, int]) -> list[Stratum]:
    """Rank MBIDs by event count and split into popular/medium/long-tail strata."""
    ranked = sorted(track_counts.items(), key=lambda item: (-item[1], item[0]))
    total = len(ranked)
    if total == 0:
        raise MetadataPilotError("No nonblank track MBIDs were found")
    popular_size = max(1, math.ceil(total * POPULAR_FRACTION))
    medium_size = max(1, math.ceil(total * MEDIUM_FRACTION))
    if popular_size + medium_size >= total:
        raise MetadataPilotError("Frequency strata would overlap for this dataset")

    definitions = [
        ("popular", "top 1% by event count", popular_size, ranked[:popular_size], 1),
        (
            "medium",
            "next 9% by event count",
            medium_size,
            ranked[popular_size : popular_size + medium_size],
            popular_size + 1,
        ),
        (
            "long_tail",
            "remaining 90% by event count",
            total - popular_size - medium_size,
            ranked[popular_size + medium_size :],
            popular_size + medium_size + 1,
        ),
    ]
    strata = []
    for name, definition, denominator, members, first_rank in definitions:
        prepared = [
            {"mbid": mbid, "event_count": count, "overall_rank": first_rank + index}
            for index, (mbid, count) in enumerate(members)
        ]
        strata.append(Stratum(name, definition, denominator, prepared))
    return strata


def sample_track_mbids(strata: list[Stratum], seed: int = SEED) -> list[dict[str, Any]]:
    """Draw a fixed, stratified sample without replacement."""
    rng = random.Random(seed)
    samples: list[dict[str, Any]] = []
    for stratum in strata:
        picks = rng.sample(stratum.members, min(SAMPLE_PER_STRATUM, len(stratum.members)))
        for item in picks:
            samples.append(
                {
                    "original_track_mbid": item["mbid"],
                    "resolved_track_mbid": None,
                    "source_event_count": item["event_count"],
                    "frequency_rank": item["overall_rank"],
                    "frequency_stratum": stratum.name,
                    "stratum_definition": stratum.definition,
                    "stratum_denominator": stratum.denominator,
                }
            )
    if len({item["original_track_mbid"] for item in samples}) != len(samples):
        raise MetadataPilotError("Sampled MBIDs are not distinct")
    return samples


def sample_missing_pairs(
    pairs: dict[tuple[str, str], int], seed: int = SEED
) -> list[dict[str, Any]]:
    """Draw distinct provisional artist/track pairs with blank track MBIDs."""
    keys = sorted(pairs)
    rng = random.Random(seed)
    selected = rng.sample(keys, min(MISSING_PAIR_SAMPLE_SIZE, len(keys)))
    return [
        {
            "artist_name": artist,
            "track_name": track,
            "original_track_mbid": None,
            "resolved_track_mbid": None,
            "assigned_track_mbid": None,
            "source_blank_mbid_event_count": pairs[(artist, track)],
        }
        for artist, track in selected
    ]


def normalize_text(value: str | None) -> str:
    """Normalise a name for conservative exact-match comparison only."""
    if not value:
        return ""
    folded = value.casefold()
    without_punctuation = re.sub(r"[^\w\s]+", " ", folded)
    return " ".join(without_punctuation.split())


def artist_names_from_credit(payload: dict[str, Any]) -> list[str]:
    """Extract credited artist names from a recording payload."""
    names: list[str] = []
    for credit in payload.get("artist-credit") or []:
        artist = credit.get("artist") or {}
        name = artist.get("name") or credit.get("name")
        if name:
            names.append(str(name))
    return names


def artist_mbids_from_credit(payload: dict[str, Any]) -> list[str]:
    """Extract credited artist MBIDs from a recording payload."""
    mbids: list[str] = []
    for credit in payload.get("artist-credit") or []:
        artist = credit.get("artist") or {}
        mbid = artist.get("id")
        if mbid:
            mbids.append(str(mbid))
    return mbids


def _tag_list(payload: dict[str, Any], key: str) -> list[dict[str, Any]]:
    values = []
    for tag in payload.get(key) or []:
        name = tag.get("name")
        if name:
            values.append({"name": str(name), "count": int(tag.get("count") or 0)})
    return sorted(values, key=lambda item: (-item["count"], item["name"]))


def parse_recording_result(
    sample: dict[str, Any], payload: dict[str, Any] | None, result: Any
) -> dict[str, Any]:
    """Convert one recording lookup into a report row."""
    row = dict(sample)
    row["request"] = {
        "cache_hit": bool(result.cache_hit),
        "attempts": int(result.attempts),
        "network_requests": int(result.network_requests),
        "redirected": bool(result.redirected),
        "redirect_count": int(getattr(result, "redirect_count", 0)),
        "http_status": result.status_code,
    }
    if payload is None:
        row["status"] = "not_found"
        row["missing_fields"] = ["recording"]
        return row

    title = payload.get("title")
    duration = payload.get("length")
    genres = _tag_list(payload, "genres")
    tags = _tag_list(payload, "tags")
    artists = artist_names_from_credit(payload)
    missing_fields = []
    if not title:
        missing_fields.append("title")
    if not artists:
        missing_fields.append("artist")
    if duration in (None, 0):
        missing_fields.append("duration")
    if not genres:
        missing_fields.append("genres")
    if not tags:
        missing_fields.append("tags")

    resolved = payload.get("id")
    row.update(
        {
            "status": "found",
            "title": title,
            "resolved_track_mbid": str(resolved) if resolved else None,
            "duration_ms": int(duration) if isinstance(duration, (int, float)) else None,
            "artist_names": artists,
            "artist_mbids": artist_mbids_from_credit(payload),
            "genres": genres,
            "tags": tags,
            "first_release_date": payload.get("first-release-date"),
            "disambiguation": payload.get("disambiguation") or "",
            "mbid_changed_by_lookup": bool(
                resolved and str(resolved) != sample["original_track_mbid"]
            ),
            "missing_fields": missing_fields,
        }
    )
    return row


def classify_search_result(
    sample: dict[str, Any], payload: dict[str, Any] | None, result: Any
) -> dict[str, Any]:
    """Classify a search without ever assigning a candidate MBID permanently."""
    row = dict(sample)
    row["request"] = {
        "cache_hit": bool(result.cache_hit),
        "attempts": int(result.attempts),
        "network_requests": int(result.network_requests),
        "redirected": bool(result.redirected),
        "redirect_count": int(getattr(result, "redirect_count", 0)),
        "http_status": result.status_code,
    }
    row["candidates"] = []
    row["status"] = "unmatched"
    if payload is None:
        row["classification_reason"] = "no_search_response"
        return row

    wanted_artist = normalize_text(sample["artist_name"])
    wanted_track = normalize_text(sample["track_name"])
    candidates = []
    for recording in payload.get("recordings") or []:
        title = recording.get("title") or ""
        names = artist_names_from_credit(recording)
        score = float(recording.get("score") or 0.0)
        candidates.append(
            {
                "candidate_mbid": recording.get("id"),
                "title": title,
                "artist_names": names,
                "score": score,
                "duration_ms": recording.get("length"),
                "title_matches": normalize_text(title) == wanted_track,
                "artist_matches": normalize_text(" ".join(names)) == wanted_artist,
            }
        )
    row["candidates"] = candidates

    exact = [
        candidate
        for candidate in candidates
        if candidate["title_matches"] and candidate["artist_matches"]
    ]
    strong = [
        candidate for candidate in candidates if candidate["score"] >= HIGH_CONFIDENCE_MIN_SCORE
    ]
    if len(exact) == 1 and exact[0]["score"] >= HIGH_CONFIDENCE_MIN_SCORE:
        row["status"] = "high_confidence_candidate"
        row["classification_reason"] = (
            "single exact title/artist candidate with score >= 80; advisory only, "
            "not independently verified"
        )
    elif exact or len(strong) > 1:
        row["status"] = "ambiguous"
        row["classification_reason"] = "multiple or low-confidence exact candidates"
    elif len(strong) == 1:
        row["status"] = "ambiguous"
        row["classification_reason"] = "one strong candidate lacks exact title/artist agreement"
    else:
        row["classification_reason"] = "no candidate met conservative thresholds"
    return row


def build_search_query(artist_name: str, track_name: str) -> str:
    """Escape a conservative Lucene query for recording search."""
    def escape(value: str) -> str:
        return value.replace("\\", "\\\\").replace('"', '\\"')

    return f'artist:"{escape(artist_name)}" AND recording:"{escape(track_name)}"'


def collect_recordings(
    client: MusicBrainzClient, samples: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Look up every sampled recording and record per-request accounting."""
    rows = []
    for sample in samples:
        wait_before = getattr(client, "retry_waits_seconds", 0.0)
        try:
            result = client.lookup_recording(sample["original_track_mbid"])
        except Exception as exc:  # per-item failures are reported, never fabricated
            row = dict(sample)
            row.update(
                {
                    "status": "error",
                    "error_type": type(exc).__name__,
                    "resolved_track_mbid": None,
                    "missing_fields": [],
                }
            )
            rows.append(row)
            continue
        row = parse_recording_result(sample, result.payload, result)
        row["request"]["retry_wait_seconds"] = (
            getattr(client, "retry_waits_seconds", 0.0) - wait_before
        )
        rows.append(row)
    return rows


def collect_searches(
    client: MusicBrainzClient, samples: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Search every blank-MBID pair and record per-request accounting."""
    rows = []
    for sample in samples:
        query = build_search_query(sample["artist_name"], sample["track_name"])
        try:
            result = client.search_recordings(query, limit=5)
        except Exception as exc:
            row = dict(sample)
            row.update(
                {
                    "status": "error",
                    "error_type": type(exc).__name__,
                    "classification_reason": "request_failed",
                    "candidates": [],
                }
            )
            rows.append(row)
            continue
        row = classify_search_result(sample, result.payload, result)
        row["query"] = query
        rows.append(row)
    return rows


def percentage(numerator: float, denominator: float) -> float | None:
    """Return a percentage with an explicit zero denominator contract."""
    if denominator <= 0:
        return None
    return round(100.0 * numerator / denominator, 6)


def _request_field(row: dict[str, Any], key: str, default: Any = 0) -> Any:
    return row.get("request", {}).get(key, default)


def compute_stratum_coverage(
    lookup_rows: list[dict[str, Any]], strata: list[Stratum]
) -> list[dict[str, Any]]:
    """Report lookup, genre and tag coverage separately for each stratum."""
    result = []
    for stratum in strata:
        rows = [row for row in lookup_rows if row.get("frequency_stratum") == stratum.name]
        found = [row for row in rows if row.get("status") == "found"]
        genre_rows = [row for row in found if row.get("genres")]
        tag_rows = [row for row in found if row.get("tags")]
        duration_rows = [row for row in found if row.get("duration_ms")]
        redirected = sum(
            bool(_request_field(row, "redirected"))
            for row in rows if _request_field(row, "attempts")
        )
        result.append(
            {
                "name": stratum.name,
                "definition": stratum.definition,
                "population_denominator": stratum.denominator,
                "requested_sample": len(rows),
                "found": len(found),
                "lookup_percent_of_sample": percentage(len(found), len(rows)),
                "genres_count_among_found": len(genre_rows),
                "genres_percent_of_found": percentage(len(genre_rows), len(found)),
                "genres_percent_of_sample": percentage(len(genre_rows), len(rows)),
                "tags_count_among_found": len(tag_rows),
                "tags_percent_of_found": percentage(len(tag_rows), len(found)),
                "tags_percent_of_sample": percentage(len(tag_rows), len(rows)),
                "duration_count_among_found": len(duration_rows),
                "duration_percent_of_found": percentage(len(duration_rows), len(found)),
                "redirected_lookups": redirected,
            }
        )
    return result


def compute_population_weighted_estimates(
    lookup_rows: list[dict[str, Any]], strata: list[Stratum]
) -> dict[str, Any]:
    """Expand stratum-specific rates to the distinct-MBID pool using known sizes."""
    by_stratum = compute_stratum_coverage(lookup_rows, strata)
    pool = sum(stratum.denominator for stratum in strata)
    if pool <= 0:
        raise MetadataPilotError("Cannot weight coverage with an empty MBID pool")

    estimated_found = 0.0
    estimated_genres = 0.0
    estimated_tags = 0.0
    for stratum, row in zip(strata, by_stratum):
        sample = row["requested_sample"]
        if sample <= 0:
            continue
        estimated_found += stratum.denominator * row["found"] / sample
        estimated_genres += stratum.denominator * row["genres_count_among_found"] / sample
        estimated_tags += stratum.denominator * row["tags_count_among_found"] / sample

    return {
        "pool_denominator": pool,
        "lookup_success_percent_of_pool": percentage(estimated_found, pool),
        "genres_percent_of_pool": percentage(estimated_genres, pool),
        "tags_percent_of_pool": percentage(estimated_tags, pool),
        "genres_percent_of_found": percentage(estimated_genres, estimated_found),
        "tags_percent_of_found": percentage(estimated_tags, estimated_found),
        "estimated_found_recordings": round(estimated_found),
        "estimated_recordings_with_genres": round(estimated_genres),
        "estimated_recordings_with_tags": round(estimated_tags),
        "method": (
            "Design-based expansion: stratum sample proportions are weighted by each "
            "stratum's share of the 961,416 distinct nonblank MBIDs. These are estimates, "
            "not measured full-catalog counts."
        ),
        "limitations": (
            "Only 100 MBIDs were drawn per stratum; estimates are sensitive to a single "
            "not_found or missing-field case, assume the sampled MBIDs represent their "
            "stratum, and describe current MusicBrainz data rather than historical "
            "metadata at listening time."
        ),
    }


def _wire_requests(row: dict[str, Any]) -> int:
    """Older reports recorded attempts and a redirect flag, giving a lower bound."""
    attempts = int(_request_field(row, "attempts"))
    if not attempts:
        return 0
    hops = _request_field(row, "redirect_count", int(bool(_request_field(row, "redirected"))))
    return max(int(_request_field(row, "network_requests")), attempts + int(hops))


def compute_request_reconciliation(
    lookup_rows: list[dict[str, Any]],
    search_rows: list[dict[str, Any]],
    client: MusicBrainzClient,
) -> dict[str, Any]:
    """Reconcile logical calls, attempts, retries, redirects and cache hits."""
    lookup_attempts = sum(int(_request_field(row, "attempts", 0)) for row in lookup_rows)
    search_attempts = sum(int(_request_field(row, "attempts", 0)) for row in search_rows)
    logical_attempts = lookup_attempts + search_attempts
    live_rows = [r for r in (*lookup_rows, *search_rows) if _request_field(r, "attempts")]
    redirected_lookups = sum(
        bool(_request_field(r, "redirected")) for r in lookup_rows if _request_field(r, "attempts")
    )
    wire_lower_bound = sum(_wire_requests(row) for row in live_rows)
    redirect_hops = wire_lower_bound - logical_attempts
    cache_hits = int(client.cache_hits)
    client_network_requests = int(client.network_requests)
    return {
        "logical_lookup_calls": len(lookup_rows),
        "logical_search_calls": len(search_rows),
        "logical_item_calls": len(lookup_rows) + len(search_rows),
        "lookup_attempts": lookup_attempts,
        "search_attempts": search_attempts,
        "recorded_http_attempts": logical_attempts,
        "retries_after_first_attempt": logical_attempts - len(live_rows),
        "redirected_lookups": redirected_lookups,
        "minimum_redirect_hops": redirect_hops,
        "minimum_wire_http_requests": wire_lower_bound,
        "network_requests_field": client_network_requests,
        "network_requests_semantics": (
            "Live legacy client counted logical HTTP attempts and auto-followed redirects "
            "inside requests; corrected client counts every wire hop."
        ),
        "legacy_wire_undercount": max(0, wire_lower_bound - client_network_requests),
        "cache_hits": cache_hits,
        "total_attempts_plus_cache_hits": logical_attempts + cache_hits,
        "retry_waits_seconds": round(float(getattr(client, "retry_waits_seconds", 0.0)), 3),
        "throttle_calls": int(getattr(client, "throttle_calls", client_network_requests)),
        "throttle_scope": (
            "Corrected client throttles every actual HTTP request, including each "
            "redirect hop; cache hits do not touch the network or consume throttle time."
        ),
    }


def compute_capacity_planning(
    *,
    pool_size: int,
    blank_pair_count: int,
    min_interval_seconds: float,
    cache_dir: Path,
    lookup_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Estimate full-catalog request time and cache storage from pilot evidence."""
    cache_files = sorted(Path(cache_dir).glob("*.json")) if Path(cache_dir).exists() else []
    cache_bytes = sum(path.stat().st_size for path in cache_files)
    avg_cache_bytes = cache_bytes / len(cache_files) if cache_files else None
    live = [row for row in lookup_rows if _request_field(row, "attempts")]
    representative = bool(live) and len(live) == len(lookup_rows)
    wire_per_lookup = sum(map(_wire_requests, live)) / len(live) if representative else None
    waits = [_request_field(row, "retry_wait_seconds", None) for row in live]
    retry_rate = sum(waits) / len(live) if representative and None not in waits else None
    ideal_days = pool_size * min_interval_seconds / 86400.0
    wire_days = ideal_days * wire_per_lookup if representative else None
    retry_days = pool_size * retry_rate / 86400.0 if retry_rate is not None else None
    blank_pair_days = blank_pair_count * min_interval_seconds / 86400.0
    return {
        "distinct_track_mbid_pool": pool_size,
        "distinct_blank_mbid_pairs": blank_pair_count,
        "ideal_requests_for_lookup_pool": pool_size,
        "ideal_days_at_min_interval": round(ideal_days, 2),
        "observed_wire_requests_per_lookup": round(wire_per_lookup, 6) if representative else None,
        "estimated_wire_requests_for_pool": (
            round(pool_size * wire_per_lookup) if representative else None
        ),
        "estimated_wire_days_at_min_interval": round(wire_days, 2) if representative else None,
        "observed_retry_seconds_per_lookup": (
            round(retry_rate, 6) if retry_rate is not None else None
        ),
        "estimated_extra_retry_days": round(retry_days, 2) if retry_days is not None else None,
        "estimated_combined_days": (
            round(wire_days + retry_days, 2) if retry_days is not None else None
        ),
        "optional_blank_pair_search_ideal_days": round(blank_pair_days, 2),
        "cache_files_measured": len(cache_files),
        "cache_bytes_measured": cache_bytes,
        "mean_cache_bytes_per_success": round(avg_cache_bytes) if avg_cache_bytes else None,
        "estimated_json_cache_gb": (
            round(avg_cache_bytes * pool_size / 1e9, 2) if avg_cache_bytes else None
        ),
        "alternatives": (
            "Selective enrichment by popularity/model need, on-demand caching, or official "
            "MusicBrainz database dumps loaded into PostgreSQL (mbdump.tar.bz2 plus "
            "mbdump-derived.tar.bz2 for genres/tags) avoid per-record Web Service throttling."
        ),
        "dump_reference": "https://musicbrainz.org/doc/MusicBrainz_Database/Download",
        "note": (
            "Cold-cache estimates require a fully live lookup sample. Older reports supply a lower "
            "bound on redirect hops and lack lookup-specific wait times. Null means unavailable."
        ),
    }


def git_revision(root: Path) -> str:
    """Read the short Git revision without changing repository state."""
    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            check=True,
        )
        return completed.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def make_report(
    *,
    root: Path,
    event_path: Path,
    sha256: str,
    scan: ScanResult,
    strata: list[Stratum],
    samples: list[dict[str, Any]],
    pairs: list[dict[str, Any]],
    lookup_rows: list[dict[str, Any]],
    search_rows: list[dict[str, Any]],
    client: MusicBrainzClient,
    user_agent_valid: bool,
    config: dict[str, Any],
) -> dict[str, Any]:
    """Assemble the JSON report with explicit denominators and checks."""
    found_rows = [row for row in lookup_rows if row["status"] == "found"]
    requested = len(lookup_rows)
    found = len(found_rows)
    coverage = lambda field: sum(1 for row in found_rows if row.get(field))  # noqa: E731

    search_counts = {
        status: sum(1 for row in search_rows if row["status"] == status)
        for status in ("high_confidence_candidate", "ambiguous", "unmatched", "error")
    }
    stratum_coverage = compute_stratum_coverage(lookup_rows, strata)
    weighted = compute_population_weighted_estimates(lookup_rows, strata)
    reconciliation = compute_request_reconciliation(lookup_rows, search_rows, client)
    capacity = compute_capacity_planning(
        pool_size=len(scan.track_counts),
        blank_pair_count=len(scan.missing_pairs),
        min_interval_seconds=config["min_interval_seconds"],
        cache_dir=config["cache_dir"],
        lookup_rows=lookup_rows,
    )

    checks = {
        "user_agent_valid": user_agent_valid,
        "raw_sha256_matches_baseline": sha256 == EXPECTED_EVENT_SHA256,
        "event_file_parsed_without_malformed_records": scan.malformed_records == 0,
        "sample_size_300": requested == 300,
        "sample_distinct": len({row["original_track_mbid"] for row in lookup_rows}) == requested,
        "strata_have_100_each": all(
            sum(1 for row in lookup_rows if row["frequency_stratum"] == stratum.name) == 100
            for stratum in strata
        ),
        "search_sample_size_30": len(search_rows) == 30,
        "search_pairs_distinct": len(
            {(row["artist_name"], row["track_name"]) for row in search_rows}
        ) == len(search_rows),
        "original_and_resolved_fields_separate": all(
            "original_track_mbid" in row and "resolved_track_mbid" in row
            for row in (*lookup_rows, *search_rows)
        ),
        "no_permanent_mbid_assignment": all(
            row.get("assigned_track_mbid") is None for row in search_rows
        ),
        "lookup_statuses_valid": all(
            row["status"] in {"found", "not_found", "error"} for row in lookup_rows
        ),
        "search_statuses_valid": all(
            row["status"] in set(search_counts) for row in search_rows
        ),
        "request_errors_zero": not any(
            row["status"] == "error" for row in (*lookup_rows, *search_rows)
        ),
        "stratum_coverage_reconciles": (
            sum(row["genres_count_among_found"] for row in stratum_coverage) == coverage("genres")
            and sum(row["tags_count_among_found"] for row in stratum_coverage) == coverage("tags")
            and sum(row["found"] for row in stratum_coverage) == found
        ),
        "request_accounting_reconciles": (
            reconciliation["retries_after_first_attempt"] >= 0
            and reconciliation["recorded_http_attempts"]
            == reconciliation["logical_item_calls"] - reconciliation["cache_hits"]
            + reconciliation["retries_after_first_attempt"]
            and reconciliation["minimum_wire_http_requests"]
            >= reconciliation["recorded_http_attempts"]
        ),
        "high_confidence_candidates_not_verified": all(
            row["status"] != "verified" and row.get("assigned_track_mbid") is None
            for row in search_rows
        ),
    }

    report = {
        "schema_version": SCHEMA_VERSION,
        "script_version": SCRIPT_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "git_revision": git_revision(root),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "requests": requests.__version__,
            "virtual_environment": sys.prefix,
            "user_agent_source": config["user_agent_source"],
            "user_agent_valid": user_agent_valid,
        },
        "dataset": {
            "event_file": str(event_path),
            "sha256": sha256,
            "expected_sha256": EXPECTED_EVENT_SHA256,
            "total_physical_records": scan.total_records,
            "valid_records": scan.valid_records,
            "malformed_records": scan.malformed_records,
            "nonblank_track_mbid_events": scan.nonblank_track_events,
            "blank_track_mbid_events": scan.blank_track_events,
        },
        "sampling": {
            "random_seed": SEED,
            "method": (
                "One read-only streaming pass counted nonblank track MBIDs. MBIDs "
                "were ranked by event count with MBID as a deterministic tie-break, "
                "split into top 1% / next 9% / remaining 90%, and 100 MBIDs were "
                "drawn without replacement from each stratum with random.Random(42). "
                "Blank-MBID (artist_name, track_name) pairs were sampled separately "
                "with the same seed. No listener identifiers are retained."
            ),
            "track_mbid_pool": len(scan.track_counts),
            "excluded_blank_track_mbid_events": scan.blank_track_events,
            "eligible_blank_mbid_pair_events": scan.eligible_missing_events,
            "distinct_blank_mbid_pairs": len(scan.missing_pairs),
            "strata": [
                {
                    "name": stratum.name,
                    "definition": stratum.definition,
                    "denominator": stratum.denominator,
                    "denominator_fraction_of_pool": round(
                        stratum.denominator / len(scan.track_counts), 6
                    ),
                    "sample_size": 100,
                }
                for stratum in strata
            ],
            "recording_samples": samples,
            "missing_pair_samples": pairs,
        },
        "api_policy": {
            "base_url": config["base_url"],
            "min_interval_seconds": config["min_interval_seconds"],
            "timeout_seconds": list(config["timeout_seconds"]),
            "max_attempts": config["max_attempts"],
            "backoff_base_seconds": config["backoff_base_seconds"],
            "max_backoff_seconds": config["max_backoff_seconds"],
            "cache_dir": str(config["cache_dir"]),
            "cache_scope": "successful JSON responses only; failures are not cached",
            "redirects": (
                "manual bounded hops are throttled, counted and recorded separately"
            ),
            "throttle_scope": (
                "every actual HTTP request, including redirect hops; cache hits do not "
                "touch the network or consume throttle time"
            ),
            "attribution_and_licence": ATTRIBUTION,
            "non_commercial": True,
            "contact_disclosed": False,
        },
        "metadata": {
            "requested_recordings": requested,
            "lookups_found": found,
            "lookups_not_found": sum(1 for row in lookup_rows if row["status"] == "not_found"),
            "lookups_error": sum(1 for row in lookup_rows if row["status"] == "error"),
            "lookup_success_rate_percent_of_requested": percentage(found, requested),
            "coverage_among_found": {
                "title_count": coverage("title"),
                "title_percent": percentage(coverage("title"), found),
                "artist_count": coverage("artist_names"),
                "artist_percent": percentage(coverage("artist_names"), found),
                "duration_count": coverage("duration_ms"),
                "duration_percent": percentage(coverage("duration_ms"), found),
                "genres_count": coverage("genres"),
                "genres_percent": percentage(coverage("genres"), found),
                "tags_count": coverage("tags"),
                "tags_percent": percentage(coverage("tags"), found),
                "denominator": found,
            },
            "coverage_of_all_requested": {
                "title_percent": percentage(coverage("title"), requested),
                "artist_percent": percentage(coverage("artist_names"), requested),
                "duration_percent": percentage(coverage("duration_ms"), requested),
                "genres_percent": percentage(coverage("genres"), requested),
                "tags_percent": percentage(coverage("tags"), requested),
                "denominator": requested,
            },
            "redirected_lookups": reconciliation["redirected_lookups"],
            "minimum_redirect_hops": reconciliation["minimum_redirect_hops"],
            "mbid_changed_by_lookup": sum(
                1 for row in lookup_rows if row.get("mbid_changed_by_lookup") is True
            ),
            "by_stratum": stratum_coverage,
            "population_weighted_estimates": weighted,
            "items": lookup_rows,
        },
        "missing_mbid_search": {
            "requested_pairs": len(search_rows),
            "high_confidence_candidates": search_counts["high_confidence_candidate"],
            "ambiguous": search_counts["ambiguous"],
            "unmatched": search_counts["unmatched"],
            "errors": search_counts["error"],
            "high_confidence_candidate_percent_of_requested": percentage(
                search_counts["high_confidence_candidate"], len(search_rows)
            ),
            "ambiguous_percent_of_requested": percentage(
                search_counts["ambiguous"], len(search_rows)
            ),
            "unmatched_percent_of_requested": percentage(
                search_counts["unmatched"], len(search_rows)
            ),
            "identity_verification_status": (
                "none; matches are high-confidence advisory candidates, not independently "
                "verified identities"
            ),
            "assignment_policy": (
                "Candidates are advisory only. assigned_track_mbid stays null and "
                "no result is written back to the source dataset."
            ),
            "items": search_rows,
        },
        "request_accounting": {
            "network_requests": client.network_requests,
            "cache_hits": reconciliation["cache_hits"],
            "retry_waits_seconds": reconciliation["retry_waits_seconds"],
            "total_api_calls": reconciliation["total_attempts_plus_cache_hits"],
            "reconciliation": reconciliation,
            "cache_replay": {
                "status": "not_run_by_this_report",
                "note": (
                    "A separate cache-replay report is written to "
                    "artifacts/metrics/metadata_pilot_cachecheck.json."
                ),
            },
        },
        "capacity_planning": capacity,
        "checks": checks,
        "overall_status": "PASS" if all(checks.values()) else "FAIL",
    }
    return report


def write_report(path: Path, report: dict[str, Any], user_agent: str) -> None:
    """Write JSON only after proving the contact string is absent."""
    serialized = json.dumps(report, ensure_ascii=False, indent=2)
    if user_agent in serialized:
        raise MetadataPilotError("Refusing to write a report containing the User-Agent contact")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(serialized + "\n", encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--cache-dir", type=Path, default=None)
    parser.add_argument("--min-interval", type=float, default=DEFAULT_MIN_INTERVAL_SECONDS)
    parser.add_argument("--connect-timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS[0])
    parser.add_argument("--read-timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS[1])
    parser.add_argument("--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    root = args.project_root.resolve()
    data_dir = (args.data_dir or root / "data" / "raw" / "lastfm-dataset-1K").resolve()
    event_path = data_dir / EVENT_FILENAME
    output = (args.output or root / "artifacts" / "metrics" / "metadata_pilot.json").resolve()
    cache_dir = (
        args.cache_dir or root / "data" / "metadata" / "musicbrainz_pilot" / "cache"
    ).resolve()

    output = validate_output_path(output, data_dir)
    if cache_dir == data_dir or data_dir in cache_dir.parents:
        raise MetadataPilotError("cache must be outside the raw dataset directory")
    if not event_path.exists():
        raise MetadataPilotError(f"Missing event file: {event_path.name}")
    user_agent = load_user_agent(root / ".env")
    sha256 = sha256_file(event_path)
    if sha256 != EXPECTED_EVENT_SHA256:
        raise MetadataPilotError("Raw dataset SHA-256 does not match the Step 2.3 baseline")

    print("[INFO] scanning raw events read-only")
    scan = scan_event_file(event_path)
    strata = build_strata(scan.track_counts)
    samples = sample_track_mbids(strata)
    pairs = sample_missing_pairs(scan.missing_pairs)
    print(
        f"[INFO] sampled {len(samples)} recording MBIDs and {len(pairs)} blank-MBID pairs"
    )

    client = MusicBrainzClient(
        user_agent,
        cache_dir,
        min_interval_seconds=args.min_interval,
        timeout=(args.connect_timeout, args.read_timeout),
        max_attempts=args.max_attempts,
    )
    print("[INFO] collecting recording metadata through MusicBrainz")
    lookup_rows = collect_recordings(client, samples)
    print("[INFO] searching ambiguous blank-MBID pairs")
    search_rows = collect_searches(client, pairs)

    config = {
        "user_agent_source": "local .env (value not emitted)",
        "base_url": "https://musicbrainz.org/ws/2",
        "min_interval_seconds": args.min_interval,
        "timeout_seconds": (args.connect_timeout, args.read_timeout),
        "max_attempts": args.max_attempts,
        "backoff_base_seconds": 1.0,
        "max_backoff_seconds": 30.0,
        "cache_dir": cache_dir,
    }
    report = make_report(
        root=root,
        event_path=event_path,
        sha256=sha256,
        scan=scan,
        strata=strata,
        samples=samples,
        pairs=pairs,
        lookup_rows=lookup_rows,
        search_rows=search_rows,
        client=client,
        user_agent_valid=True,
        config=config,
    )
    write_report(output, report, user_agent)
    print(
        f"[INFO] report: {output} | status={report['overall_status']} "
        f"network_requests={client.network_requests} cache_hits={client.cache_hits}"
    )
    return 0 if report["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
