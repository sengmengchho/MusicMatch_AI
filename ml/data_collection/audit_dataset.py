"""Memory-bounded full-dataset quality audit for the Last.fm 1K dataset.

Step 2.5 audits all published listening events. The module never modifies,
cleans, deduplicates, repairs, imputes, filters or re-exports the raw data. It
performs one streaming pass, keeps only fixed-size numeric hash buffers and a
few bounded dictionaries, and reports counts without ever emitting individual
listening histories, demographics or identifiers.

Counting model
--------------
Counts are explicitly classified in ``metrics['measurement_exactness']``:

* **Exact** counts come from direct record-level counters or from bounded
  dictionaries/sets (record accounting, missing values, format validity,
  timestamps, encoding counters, user/artist cardinalities and artist identity).
* **Hash-based** counts compress values into 64-bit content hashes held in
  preallocated ``int64`` arrays and sorted in place (record, item, pair,
  user-item-timestamp and track-MBID distinctness, matrix items/pairs, and all
  distributions derived from those run lengths). They are exact *for the stored
  64-bit values*; the only theoretical error is a 64-bit hash collision.

The reported ``hash_collision_probability_bound`` is the union-bound upper bound
``n * (n - 1) / 2**65``, valid when the salted Python hashes behave as independent
uniform draws over 2**64 values. That uniform-hash assumption is a model, not a
cryptographic guarantee. A Poisson approximation is also reported separately.
Candidate duplicate groups located by hash are confirmed by a byte-level re-read
of only those original lines; no field values are emitted.

The audit distinguishes:

* empty values (zero-length fields),
* whitespace-only values (non-empty but blank after trimming), and
* values with an invalid format (user-id shape, timestamp shape, MBID shape).

Missing means empty **or** whitespace-only. Format validity is a purely syntactic
check; MusicBrainz existence is never contacted or asserted.
"""

from __future__ import annotations

import argparse
import calendar
import json
import math
import platform
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

import numpy as np

from ml.data_collection.explore_dataset import to_jsonable
from ml.data_collection.verify_dataset import (
    EVENT_COLUMNS,
    EVENT_FILENAME,
    PUBLISHER_EVENT_LINES,
    PUBLISHER_UNIQUE_USERS,
    validate_output_path,
)

SCRIPT_VERSION = "1.0.0"
DEFAULT_DATA_DIR = Path("data/raw/lastfm-dataset-1K")
DEFAULT_REPORT_PATH = Path("artifacts/metrics/dataset_quality_audit.json")
DEFAULT_FIGURE_DIR = Path("artifacts/figures/quality_audit")

DOCUMENTED_COLLECTION_END = "2009-05-05"
VERIFIED_EVENTS_SHA256 = (
    "529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a"
)
PROGRESS_EVERY = 2_000_000

USER_PATTERN = re.compile(r"\Auser_\d{6}\Z")
UUID_PATTERN = re.compile(
    r"\A[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\Z"
)
# C0 controls except TAB (0x09), LF (0x0A) and CR (0x0D), plus DEL (0x7F).
CONTROL_PATTERN = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
POSSIBLE_MOJIBAKE_MARKERS = ("\ufffd", "Ã", "Â", "â€")

USER_INDEX = 0
TIMESTAMP_INDEX = 1
ARTIST_MBID_INDEX = 2
ARTIST_NAME_INDEX = 3
TRACK_MBID_INDEX = 4
TRACK_NAME_INDEX = 5

ProgressCallback = Callable[[int, int], None]


class AuditError(ValueError):
    """Raised for invalid audit configuration or unsafe output paths."""


class CapacityError(AuditError):
    """Raised when the fixed buffers are too small for the observed records."""


class TotalRecordCountError(AuditError):
    """Raised when the observed record count differs from the expected total."""


class SourceChangedError(AuditError):
    """Raised when the source file changes while it is being audited."""


@dataclass
class AuditResult:
    """Container holding the computed metrics and plotting arrays."""

    metrics: dict[str, Any]
    charts: dict[str, Any]
    elapsed_seconds: float
    observed_total_records: int
    source_size_before: int
    source_size_after: int
    source_unchanged: bool
    peak_rss_kb: int | None


@dataclass
class _ColumnCounters:
    """Per-column empty / whitespace-only / invalid counters."""

    empty: list[int] = field(default_factory=lambda: [0] * len(EVENT_COLUMNS))
    whitespace_only: list[int] = field(default_factory=lambda: [0] * len(EVENT_COLUMNS))
    invalid: list[int] = field(default_factory=lambda: [0] * len(EVENT_COLUMNS))


def _peak_rss_kb() -> int | None:
    try:
        import resource  # noqa: PLC0415 - Unix-only, imported lazily
    except (ImportError, OSError):
        return None
    try:
        usage = resource.getrusage(resource.RUSAGE_SELF)
    except (ValueError, OSError):
        return None
    # Linux reports kilobytes; macOS reports bytes. Normalise to kilobytes.
    if sys.platform == "darwin":
        return int(usage.ru_maxrss // 1024)
    return int(usage.ru_maxrss)


def is_blank(value: str) -> bool:
    """Return True when a value is empty or only whitespace."""
    return value == "" or value.strip() == ""


def is_uuid(value: str) -> bool:
    """Return True when a non-empty value matches the canonical UUID shape."""
    return bool(value) and UUID_PATTERN.match(value) is not None


def parse_timestamp(value: str) -> tuple[int, int, int, int, int, int] | None:
    """Strictly parse ``YYYY-MM-DDTHH:MM:SSZ`` into its integer parts.

    Returns ``None`` for any value that is not a real, in-range UTC timestamp.
    No timezone conversion is performed beyond validating the trailing ``Z``.
    """
    if len(value) != 20:
        return None
    if (
        value[4] != "-"
        or value[7] != "-"
        or value[10] != "T"
        or value[13] != ":"
        or value[16] != ":"
        or value[19] != "Z"
    ):
        return None
    try:
        year = int(value[0:4])
        month = int(value[5:7])
        day = int(value[8:10])
        hour = int(value[11:13])
        minute = int(value[14:16])
        second = int(value[17:19])
    except ValueError:
        return None
    if not (1 <= month <= 12):
        return None
    if not (1970 <= year <= 2100):
        return None
    if not (1 <= day <= calendar.monthrange(year, month)[1]):
        return None
    if not (0 <= hour <= 23 and 0 <= minute <= 59 and 0 <= second <= 59):
        return None
    return year, month, day, hour, minute, second


def collision_probability(distinct_values: int) -> float:
    """Return the union-bound upper bound on any 64-bit hash collision.

    Valid under the assumption that each hash is an independent uniform draw
    from 2**64 values. The bound is ``n * (n - 1) / (2 * 2**64)``; it is a
    conservative upper bound, unlike the Poisson approximation below.
    """
    n = max(0, int(distinct_values))
    if n < 2:
        return 0.0
    return float(n * (n - 1) / (2.0 * (2**64)))


def collision_probability_poisson(distinct_values: int) -> float:
    """Return the Poisson approximation ``1 - exp(-n(n-1)/(2*2**64))``.

    This is slightly below the union bound and a close approximation to the exact
    probability (marginally above it for a finite hash space). It is reported only
    for context; ``collision_probability`` is the value used as the upper bound.
    """
    n = max(0, int(distinct_values))
    if n < 2:
        return 0.0
    exponent = -(n * (n - 1)) / (2.0 * (2**64))
    return float(-math.expm1(exponent))


# ---------------------------------------------------------------------------
# Counting helpers (pure and unit-testable)
# ---------------------------------------------------------------------------


def sorted_distinct_count(values: np.ndarray) -> int:
    """Sort a 1-D array in place and return the number of distinct values."""
    if values.size == 0:
        return 0
    values.sort()
    return 1 + int(np.count_nonzero(values[1:] != values[:-1]))


def run_lengths(sorted_values: np.ndarray) -> np.ndarray:
    """Return the length of each run of equal values in an ascending array."""
    if sorted_values.size == 0:
        return np.empty(0, dtype=np.int64)
    change = np.empty(sorted_values.size, dtype=bool)
    change[0] = True
    np.not_equal(sorted_values[1:], sorted_values[:-1], out=change[1:])
    boundaries = np.flatnonzero(change)
    return np.diff(np.append(boundaries, sorted_values.size)).astype(np.int64)


def duplicate_line_groups(values: np.ndarray, lines: np.ndarray) -> list[list[int]]:
    """Return ascending original line numbers for each equal-hash group > 1.

    ``values`` may already be sorted; a stable argsort preserves the association
    with ``lines`` without mutating either input.
    """
    if values.size < 2:
        return []
    order = np.argsort(values, kind="stable")
    ordered = values[order]
    change = np.empty(ordered.size, dtype=bool)
    change[0] = True
    np.not_equal(ordered[1:], ordered[:-1], out=change[1:])
    starts = np.flatnonzero(change)
    ends = np.append(starts[1:], ordered.size)
    groups: list[list[int]] = []
    for start, end in zip(starts, ends):
        if end - start > 1:
            groups.append(sorted(int(line) for line in lines[order[start:end]]))
    return groups


def confirm_duplicate_candidates(
    path: Path,
    record_groups: list[list[int]],
    trip_groups: list[list[int]],
) -> dict[str, Any]:
    """Re-read only candidate lines and verify them byte-for-byte.

    The return value contains line numbers and field names only; no field values,
    listener identities or listening histories are emitted.
    """
    targets = {line for group in (*record_groups, *trip_groups) for line in group}
    originals: dict[int, bytes] = {}
    if targets:
        with path.open("rb") as handle:
            for lineno, raw in enumerate(handle, start=1):
                if lineno in targets:
                    originals[lineno] = raw
                    if len(originals) == len(targets):
                        break

    field_names = tuple(EVENT_COLUMNS)
    key_indices = tuple(
        EVENT_COLUMNS.index(name)
        for name in ("user_id", "timestamp", "artist_name", "track_name")
    )

    key_names = {field_names[index] for index in key_indices}

    def describe(group: list[int]) -> dict[str, Any]:
        rows = [originals.get(line) for line in group]
        present = [row for row in rows if row is not None]
        byte_identical = bool(present) and len(present) == len(rows) and all(
            row == present[0] for row in present
        )
        fields = [
            row.rstrip(b"\r\n").decode("utf-8").split("\t") for row in present
        ]
        differing = [
            field_names[index]
            for index in range(len(field_names))
            if len({row[index] for row in fields if len(row) > index}) > 1
        ]
        return {
            "lines": list(group),
            "retrieved": len(present) == len(rows),
            "byte_identical": bool(byte_identical),
            "key_fields_identical": not (set(differing) & key_names),
            "differing_fields": differing,
        }

    record_details = [describe(group) for group in record_groups]
    trip_details = [describe(group) for group in trip_groups]
    return {
        "method": (
            "byte-level re-read of candidate line numbers only; no field values "
            "or listener identifiers are emitted"
        ),
        "record_groups": record_details,
        "trip_groups": trip_details,
        "confirmed_exact_duplicate_records": sum(
            len(group["lines"]) - 1
            for group in record_details
            if group["retrieved"] and group["byte_identical"]
        ),
        "confirmed_repeated_user_item_timestamp_candidates": sum(
            len(group["lines"]) - 1
            for group in trip_details
            if group["retrieved"] and group["key_fields_identical"]
        ),
        "note": (
            "A user-item-timestamp candidate may differ in non-key fields such "
            "as track_mbid; that is reported, never silently resolved."
        ),
    }


def describe_counts(values: Iterable[int]) -> dict[str, Any]:
    """Return descriptive statistics for a collection of non-negative counts."""
    array = np.asarray(list(values), dtype=np.float64)
    if array.size == 0:
        return {
            "count": 0,
            "total": 0,
            "mean": None,
            "median": None,
            "min": None,
            "max": None,
            "std": None,
            "p25": None,
            "p50": None,
            "p75": None,
            "p90": None,
            "p95": None,
            "p99": None,
        }
    quantiles = np.percentile(array, [25, 50, 75, 90, 95, 99])
    return {
        "count": int(array.size),
        "total": int(array.sum()),
        "mean": float(array.mean()),
        "median": float(np.median(array)),
        "min": int(array.min()),
        "max": int(array.max()),
        "std": float(array.std(ddof=1)) if array.size > 1 else None,
        "p25": float(quantiles[0]),
        "p50": float(quantiles[1]),
        "p75": float(quantiles[2]),
        "p90": float(quantiles[3]),
        "p95": float(quantiles[4]),
        "p99": float(quantiles[5]),
    }


def log_histogram(values: Iterable[int], bins: int = 40) -> dict[str, Any]:
    """Return a positive-value log-binned histogram (edges as floats)."""
    array = np.asarray(list(values), dtype=np.float64)
    positive = array[array > 0]
    if positive.size == 0:
        return {"edges": [], "counts": [], "bins": 0}
    lo = 1.0
    hi = float(positive.max())
    if hi <= lo:
        hi = lo + 1.0
    raw_edges = np.logspace(math.log10(lo), math.log10(hi), num=bins + 1)
    edges = np.unique(np.round(raw_edges).astype(np.int64)).astype(np.float64)
    if edges.size < 2:
        edges = np.array([lo, hi + 1.0], dtype=np.float64)
    counts, _ = np.histogram(positive, bins=edges)
    return {
        "edges": [float(edge) for edge in edges],
        "counts": [int(value) for value in counts],
        "bins": int(len(counts)),
    }


def cumulative_coverage_points(
    frequencies: np.ndarray,
    fractions: Iterable[float] = (0.01, 0.05, 0.10, 0.20),
) -> list[dict[str, Any]]:
    """Top-k coverage of events over sorted-descending frequencies."""
    frequencies = np.asarray(frequencies, dtype=np.float64)
    total = float(frequencies.sum())
    if frequencies.size == 0 or total <= 0:
        return []
    ranked = np.sort(frequencies)[::-1]
    cumulative = np.cumsum(ranked)
    points: list[dict[str, Any]] = []
    for fraction in fractions:
        k = max(1, math.ceil(fraction * ranked.size))
        points.append(
            {
                "fraction": float(fraction),
                "k": int(k),
                "coverage_percent": float(100.0 * cumulative[k - 1] / total),
            }
        )
    return points


def coverage_curve(frequencies: np.ndarray, points: int = 200) -> dict[str, Any]:
    """Return a down-sampled rank-fraction versus cumulative-coverage curve."""
    frequencies = np.asarray(frequencies, dtype=np.float64)
    total = float(frequencies.sum())
    if frequencies.size == 0 or total <= 0:
        return {"rank_fraction": [], "rank": [], "cumulative_percent": []}
    ranked = np.sort(frequencies)[::-1]
    cumulative = np.cumsum(ranked) / total * 100.0
    n = ranked.size
    low = 1.0 / n
    fractions = np.unique(
        np.concatenate(([0.0], np.logspace(math.log10(low), 0.0, num=points)))
    )
    indices = np.clip((fractions * n).astype(np.int64) - 1, 0, n - 1)
    return {
        "rank_fraction": [float(value) for value in fractions],
        "rank": [int(value) for value in (indices + 1)],
        "cumulative_percent": [float(cumulative[index]) for index in indices],
    }


def top_share_percent(values: Iterable[int], top_n: int = 10) -> dict[str, Any]:
    """Return the share of the total covered by the top-N values."""
    array = np.sort(np.asarray(list(values), dtype=np.int64))[::-1]
    total = int(array.sum())
    if array.size == 0 or total <= 0:
        return {"top_n": top_n, "top_counts": [], "top_share_percent": [], "coverage_percent": None}
    head = array[:top_n]
    return {
        "top_n": int(top_n),
        "top_counts": [int(value) for value in head],
        "top_share_percent": [100.0 * float(value) / total for value in head],
        "coverage_percent": float(100.0 * head.sum() / total),
    }


def item_track_mbid_consistency(
    item_hashes: np.ndarray, track_hashes: np.ndarray
) -> dict[str, Any]:
    """Count provisional items that map to more than one distinct track MBID."""
    if item_hashes.size == 0 or item_hashes.size != track_hashes.size:
        return {
            "items_with_track_mbid": 0,
            "items_with_multiple_track_mbids": 0,
            "max_track_mbids_per_item": 0,
        }
    order = np.lexsort((track_hashes, item_hashes))
    sorted_items = item_hashes[order]
    sorted_tracks = track_hashes[order]
    new_item = np.empty(sorted_items.size, dtype=bool)
    new_item[0] = True
    np.not_equal(sorted_items[1:], sorted_items[:-1], out=new_item[1:])
    new_track = np.empty(sorted_items.size, dtype=bool)
    new_track[0] = True
    new_track[1:] = new_item[1:] | (sorted_tracks[1:] != sorted_tracks[:-1])
    group_ids = np.cumsum(new_item) - 1
    per_item = np.bincount(group_ids, weights=new_track.astype(np.int64))
    return {
        "items_with_track_mbid": int(per_item.size),
        "items_with_multiple_track_mbids": int(np.count_nonzero(per_item > 1)),
        "max_track_mbids_per_item": int(per_item.max()) if per_item.size else 0,
    }


def _set_multiplicity(mapping: dict[str, set[str]]) -> dict[str, int]:
    """Summarize how many groups hold more than one distinct value."""
    sizes = np.fromiter((len(value) for value in mapping.values()), dtype=np.int64)
    if sizes.size == 0:
        return {"groups": 0, "groups_with_multiple": 0, "max_group_size": 0}
    return {
        "groups": int(sizes.size),
        "groups_with_multiple": int(np.count_nonzero(sizes > 1)),
        "max_group_size": int(sizes.max()),
    }


# ---------------------------------------------------------------------------
# Streaming audit
# ---------------------------------------------------------------------------


def _guard_capacity(index: int, capacity: int) -> None:
    if index >= capacity:
        raise CapacityError(
            f"fixed buffers hold {capacity:,} records but more were read; "
            "raise the capacity or expected total"
        )


def audit_event_file(
    path: Path,
    *,
    expected_total_records: int | None = PUBLISHER_EVENT_LINES,
    capacity: int | None = None,
    progress_callback: ProgressCallback | None = None,
    progress_every: int = PROGRESS_EVERY,
) -> AuditResult:
    """Stream the full event file once and return quality metrics.

    ``capacity`` preallocates fixed numeric buffers. When omitted it defaults to
    ``expected_total_records`` (or a modest fallback for small fixtures).
    """
    if capacity is None:
        capacity = int(expected_total_records) if expected_total_records else 1_048_576
    if capacity <= 0:
        raise AuditError("capacity must be a positive integer")

    rec_buf = np.empty(capacity, dtype=np.int64)
    item_buf = np.empty(capacity, dtype=np.int64)
    pair_buf = np.empty(capacity, dtype=np.int64)
    pair_item_buf = np.empty(capacity, dtype=np.int64)
    trip_buf = np.empty(capacity, dtype=np.int64)
    tmb_buf = np.empty(capacity, dtype=np.int64)
    im_item_buf = np.empty(capacity, dtype=np.int64)
    im_tmb_buf = np.empty(capacity, dtype=np.int64)
    rec_line_buf = np.empty(capacity, dtype=np.int32)
    trip_line_buf = np.empty(capacity, dtype=np.int32)

    n_rec = n_item = n_pair = n_pair_item = n_trip = n_tmb = n_im = 0

    total = 0
    blank_records = 0
    decode_failures = 0
    malformed = 0
    valid_records = 0

    counters = _ColumnCounters()

    non_ascii = 0
    replacement_records = 0
    mojibake_records = 0
    control_records = 0
    control_occurrences = 0

    ts_valid = 0
    ts_invalid = 0
    ts_blank = 0
    min_ts: str | None = None
    max_ts: str | None = None
    month_counts: dict[str, int] = {}
    year_counts: dict[str, int] = {}
    date_counts: dict[str, int] = {}
    hour_counts: dict[str, int] = {}

    user_counts: dict[str, int] = {}
    matrix_user_counts: dict[str, int] = {}
    artist_name_counts: dict[str, int] = {}
    artist_mbid_counts: dict[str, int] = {}
    mbid_to_names: dict[str, set[str]] = {}
    name_to_mbids: dict[str, set[str]] = {}
    artist_valid_mbids: set[str] = set()
    artist_invalid_mbids: set[str] = set()

    artist_mbid_present = 0
    artist_mbid_valid = 0
    artist_mbid_invalid = 0
    track_mbid_present = 0
    track_mbid_valid = 0
    track_mbid_invalid = 0

    before = path.stat()
    started = time.perf_counter()

    with path.open("rb") as handle:
        for raw_line in handle:
            total += 1
            raw = raw_line.rstrip(b"\r\n")
            if not raw:
                blank_records += 1
                continue
            try:
                text = raw.decode("utf-8")
            except UnicodeDecodeError:
                decode_failures += 1
                continue
            fields = text.split("\t")
            if len(fields) != len(EVENT_COLUMNS):
                malformed += 1
                continue

            valid_records += 1
            user, timestamp, artist_mbid, artist_name, track_mbid, track_name = fields

            # ---- missing / invalid per column ---------------------------------
            column_values = (user, timestamp, artist_mbid, artist_name, track_mbid, track_name)
            for column, value in enumerate(column_values):
                if value == "":
                    counters.empty[column] += 1
                elif value.strip() == "":
                    counters.whitespace_only[column] += 1

            if not is_blank(user) and USER_PATTERN.match(user) is None:
                counters.invalid[USER_INDEX] += 1
            if not is_blank(artist_mbid) and not is_uuid(artist_mbid):
                counters.invalid[ARTIST_MBID_INDEX] += 1
            if not is_blank(track_mbid) and not is_uuid(track_mbid):
                counters.invalid[TRACK_MBID_INDEX] += 1

            # ---- duplicate raw record hash ------------------------------------
            _guard_capacity(n_rec, capacity)
            rec_buf[n_rec] = hash(raw)
            rec_line_buf[n_rec] = total
            n_rec += 1

            # ---- encoding -----------------------------------------------------
            if not text.isascii():
                non_ascii += 1
            if "\ufffd" in text:
                replacement_records += 1
            if any(marker in text for marker in POSSIBLE_MOJIBAKE_MARKERS):
                mojibake_records += 1
            control_matches = CONTROL_PATTERN.findall(text)
            if control_matches:
                control_records += 1
                control_occurrences += len(control_matches)
                if artist_name and CONTROL_PATTERN.search(artist_name) is not None:
                    counters.invalid[ARTIST_NAME_INDEX] += 1
                if track_name and CONTROL_PATTERN.search(track_name) is not None:
                    counters.invalid[TRACK_NAME_INDEX] += 1

            # ---- timestamps ---------------------------------------------------
            parsed = None if is_blank(timestamp) else parse_timestamp(timestamp)
            if is_blank(timestamp):
                ts_blank += 1
            elif parsed is None:
                ts_invalid += 1
                counters.invalid[TIMESTAMP_INDEX] += 1
            else:
                ts_valid += 1
                if min_ts is None or timestamp < min_ts:
                    min_ts = timestamp
                if max_ts is None or timestamp > max_ts:
                    max_ts = timestamp
                month_key = timestamp[:7]
                year_key = timestamp[:4]
                date_key = timestamp[:10]
                hour_key = timestamp[11:13]
                month_counts[month_key] = month_counts.get(month_key, 0) + 1
                year_counts[year_key] = year_counts.get(year_key, 0) + 1
                date_counts[date_key] = date_counts.get(date_key, 0) + 1
                hour_counts[hour_key] = hour_counts.get(hour_key, 0) + 1

            # ---- user activity ------------------------------------------------
            user_present = not is_blank(user)
            if user_present:
                user_counts[user] = user_counts.get(user, 0) + 1

            # ---- artist identity ---------------------------------------------
            artist_name_present = not is_blank(artist_name)
            artist_mbid_present_flag = not is_blank(artist_mbid)
            if artist_name_present:
                artist_name_counts[artist_name] = artist_name_counts.get(artist_name, 0) + 1
            if artist_mbid_present_flag:
                artist_mbid_counts[artist_mbid] = artist_mbid_counts.get(artist_mbid, 0) + 1
                if is_uuid(artist_mbid):
                    artist_valid_mbids.add(artist_mbid)
                else:
                    artist_invalid_mbids.add(artist_mbid)
            if artist_name_present and artist_mbid_present_flag:
                mbid_to_names.setdefault(artist_mbid, set()).add(artist_name)
                name_to_mbids.setdefault(artist_name, set()).add(artist_mbid)

            # ---- MBID format accounting --------------------------------------
            if artist_mbid_present_flag:
                artist_mbid_present += 1
                if is_uuid(artist_mbid):
                    artist_mbid_valid += 1
                else:
                    artist_mbid_invalid += 1
            if not is_blank(track_mbid):
                track_mbid_present += 1
                if is_uuid(track_mbid):
                    track_mbid_valid += 1
                else:
                    track_mbid_invalid += 1
                _guard_capacity(n_tmb, capacity)
                tmb_buf[n_tmb] = hash(track_mbid)
                n_tmb += 1

            # ---- provisional item / interaction hashes -----------------------
            track_name_present = not is_blank(track_name)
            if artist_name_present and track_name_present:
                item_hash = hash((artist_name, track_name))
                _guard_capacity(n_item, capacity)
                item_buf[n_item] = item_hash
                n_item += 1

                track_mbid_present_flag = not is_blank(track_mbid)
                if track_mbid_present_flag:
                    _guard_capacity(n_im, capacity)
                    im_item_buf[n_im] = item_hash
                    im_tmb_buf[n_im] = hash(track_mbid)
                    n_im += 1

                if user_present:
                    _guard_capacity(n_pair, capacity)
                    pair_buf[n_pair] = hash((user, artist_name, track_name))
                    n_pair += 1
                    _guard_capacity(n_pair_item, capacity)
                    pair_item_buf[n_pair_item] = item_hash
                    n_pair_item += 1
                    matrix_user_counts[user] = matrix_user_counts.get(user, 0) + 1
                    if parsed is not None:
                        _guard_capacity(n_trip, capacity)
                        trip_buf[n_trip] = hash((user, artist_name, track_name, timestamp))
                        trip_line_buf[n_trip] = total
                        n_trip += 1

            if progress_callback is not None and total % progress_every == 0:
                progress_callback(total, expected_total_records or 0)

    after = path.stat()
    elapsed = time.perf_counter() - started
    if progress_callback is not None:
        progress_callback(total, expected_total_records or total)

    source_unchanged = (
        before.st_size == after.st_size and before.st_mtime_ns == after.st_mtime_ns
    )
    if not source_unchanged:
        raise SourceChangedError("event file changed while it was being audited")
    if expected_total_records is not None and total != int(expected_total_records):
        raise TotalRecordCountError(
            f"expected {int(expected_total_records):,} records, observed {total:,}"
        )

    # ---- finalise distinct counts over the fixed buffers -------------------
    # Locate duplicate candidates *before* in-place sorting, so the stored line
    # numbers remain aligned with their original hash positions.
    rec_view = rec_buf[:n_rec]
    record_groups = duplicate_line_groups(rec_view, rec_line_buf[:n_rec])
    distinct_records = sorted_distinct_count(rec_view)
    rec_lengths = run_lengths(rec_view)
    exact_duplicates = int(n_rec - distinct_records)
    exact_duplicate_groups = int(np.count_nonzero(rec_lengths > 1)) if rec_lengths.size else 0
    max_record_multiplicity = int(rec_lengths.max()) if rec_lengths.size else 0

    trip_view = trip_buf[:n_trip]
    trip_groups = duplicate_line_groups(trip_view, trip_line_buf[:n_trip])
    confirmation = confirm_duplicate_candidates(path, record_groups, trip_groups)
    distinct_trips = sorted_distinct_count(trip_view)
    trip_lengths = run_lengths(trip_view)
    repeated_timestamp_candidates = int(n_trip - distinct_trips)
    max_trip_multiplicity = int(trip_lengths.max()) if trip_lengths.size else 0


    pair_view = pair_buf[:n_pair]
    distinct_pairs = sorted_distinct_count(pair_view)
    pair_lengths = run_lengths(pair_view)

    item_view = item_buf[:n_item]
    distinct_items = sorted_distinct_count(item_view)
    item_lengths = run_lengths(item_view)

    tmb_view = tmb_buf[:n_tmb]
    distinct_track_mbids = sorted_distinct_count(tmb_view)

    distinct_matrix_items = sorted_distinct_count(pair_item_buf[:n_pair_item])

    identity_items = item_track_mbid_consistency(
        im_item_buf[:n_im], im_tmb_buf[:n_im]
    )

    # ---- missing-value table ----------------------------------------------
    missing_rows: list[dict[str, Any]] = []
    for column, name in enumerate(EVENT_COLUMNS):
        empty = counters.empty[column]
        whitespace = counters.whitespace_only[column]
        missing = empty + whitespace
        invalid = counters.invalid[column]
        missing_rows.append(
            {
                "column": name,
                "analyzed_records": valid_records,
                "empty": int(empty),
                "whitespace_only": int(whitespace),
                "missing": int(missing),
                "nonmissing": int(valid_records - missing),
                "missing_rate_percent": (100.0 * missing / valid_records)
                if valid_records
                else None,
                "invalid_format": int(invalid),
                "invalid_rate_percent": (100.0 * invalid / valid_records)
                if valid_records
                else None,
            }
        )
    missing_by_column = {row["column"]: row for row in missing_rows}

    # ---- charts / distributions -------------------------------------------
    user_activity = describe_counts(user_counts.values())
    item_popularity = describe_counts(item_lengths.tolist())
    pair_repetition = describe_counts(pair_lengths.tolist())
    coverage_points = cumulative_coverage_points(item_lengths)
    curve = coverage_curve(item_lengths)
    item_histogram = log_histogram(item_lengths.tolist())
    user_histogram = log_histogram(user_counts.values())

    hours_sorted = [f"{hour:02d}" for hour in range(24)]

    events_after_documented_date = 0
    if ts_valid:
        for date_key, count in date_counts.items():
            if date_key > DOCUMENTED_COLLECTION_END:
                events_after_documented_date += count
    # A valid fixed-width timestamp on the documented end date is by definition
    # no later than 23:59:59Z, so "after end-of-day" and "after the date" coincide.
    events_after_documented_eod = events_after_documented_date
    distinct_dates = len(date_counts)

    month_list = sorted(month_counts)
    month_values = [int(month_counts[key]) for key in month_list]
    year_list = sorted(year_counts)
    year_values = [int(year_counts[key]) for key in year_list]
    hour_values = [int(hour_counts.get(key, 0)) for key in hours_sorted]

    # ---- matrix stats ------------------------------------------------------
    matrix_users = len(matrix_user_counts)
    matrix_items = int(distinct_matrix_items)
    possible_pairs = matrix_users * matrix_items
    density = (distinct_pairs / possible_pairs) if possible_pairs else None
    sparsity = (1.0 - density) if density is not None else None

    # ---- identity consistency ---------------------------------------------
    mbid_name_stats = _set_multiplicity(mbid_to_names)
    name_mbid_stats = _set_multiplicity(name_to_mbids)

    catalog = {
        "distinct_users": int(len(user_counts)),
        "published_unique_users": int(PUBLISHER_UNIQUE_USERS),
        "distinct_artist_names": int(len(artist_name_counts)),
        "distinct_artist_mbids": int(len(artist_mbid_counts)),
        "distinct_track_mbids": int(distinct_track_mbids),
        "distinct_provisional_items": int(distinct_items),
        "distinct_observed_user_item_pairs": int(distinct_pairs),
        "events_with_provisional_item": int(n_item),
        "events_excluded_for_blank_names": int(valid_records - n_item),
        "interaction_events": int(n_pair),
        "user_item_timestamp_events": int(n_trip),
        "definitions": {
            "provisional_item": "exact (artist_name, track_name) pair; not a permanent id",
            "observed_pair": "distinct (user_id, artist_name, track_name) with non-blank names",
            "track_mbid_distinct": "distinct non-blank track MBID strings (syntactic only)",
            "artist_mbid_distinct": "distinct non-blank artist MBID strings (syntactic only)",
        },
    }

    identity = {
        "artist_mbids_with_multiple_names": mbid_name_stats["groups_with_multiple"],
        "artist_mbids_group_count": mbid_name_stats["groups"],
        "max_names_per_artist_mbid": mbid_name_stats["max_group_size"],
        "artist_names_with_multiple_mbids": name_mbid_stats["groups_with_multiple"],
        "artist_names_group_count": name_mbid_stats["groups"],
        "max_mbids_per_artist_name": name_mbid_stats["max_group_size"],
        **identity_items,
        "note": (
            "Identity groups use non-blank raw MBID/name strings; multiple names "
            "or MBIDs are reported, not merged, and no canonical identity is created."
        ),
    }

    mbid_validation = {
        "artist": {
            "present": int(artist_mbid_present),
            "blank": int(valid_records - artist_mbid_present),
            "valid_format": int(artist_mbid_valid),
            "invalid_format": int(artist_mbid_invalid),
            "distinct_present": int(len(artist_mbid_counts)),
            "distinct_valid_format": int(len(artist_valid_mbids)),
            "distinct_invalid_format": int(len(artist_invalid_mbids)),
        },
        "track": {
            "present": int(track_mbid_present),
            "blank": int(valid_records - track_mbid_present),
            "valid_format": int(track_mbid_valid),
            "invalid_format": int(track_mbid_invalid),
            "distinct_present": int(distinct_track_mbids),
        },
        "note": (
            "Format check is syntactic UUID shape only. MusicBrainz existence "
            "was not queried and is not asserted."
        ),
    }

    duplicates = {
        "valid_records": int(n_rec),
        "distinct_records": int(distinct_records),
        "exact_duplicate_records": exact_duplicates,
        "exact_duplicate_rate_percent": (100.0 * exact_duplicates / n_rec) if n_rec else None,
        "exact_duplicate_groups": exact_duplicate_groups,
        "max_exact_multiplicity": max_record_multiplicity,
        "user_item_timestamp_events": int(n_trip),
        "distinct_user_item_timestamp": int(distinct_trips),
        "repeated_user_item_timestamp_candidates": repeated_timestamp_candidates,
        "max_user_item_timestamp_multiplicity": max_trip_multiplicity,
        "distinct_user_item_pairs": int(distinct_pairs),
        "counting_method": "64-bit hash candidates confirmed by byte-level re-read",
        "confirmation": confirmation,
        "note": (
            "Duplicate counts are hash-based candidates until confirmed by the "
            "byte-level re-read. A repeated user-item-timestamp event remains a "
            "candidate only; repeated listening at the same second is not assumed "
            "to be an error."
        ),
    }

    timestamps = {
        "valid": int(ts_valid),
        "invalid": int(ts_invalid),
        "blank": int(ts_blank),
        "min": min_ts,
        "max": max_ts,
        "distinct_dates": int(distinct_dates),
        "distinct_months": int(len(month_counts)),
        "distinct_years": int(len(year_counts)),
        "monthly_counts": [
            {"month": key, "count": int(month_counts[key])} for key in month_list
        ],
        "yearly_counts": [
            {"year": key, "count": int(year_counts[key])} for key in year_list
        ],
        "hourly_counts": [
            {"hour": key, "count": int(hour_counts.get(key, 0))} for key in hours_sorted
        ],
        "documented_end_investigation": {
            "documented_end_date": DOCUMENTED_COLLECTION_END,
            "observed_max": max_ts,
            "events_after_documented_end_date": int(events_after_documented_date),
            "events_after_documented_end_eod": int(events_after_documented_eod),
            "note": (
                "The README states collection 'till May, 5th 2009'. Counts after "
                "that date show the documented end is approximate, not a hard cut-off."
            ),
        },
    }

    encoding = {
        "non_ascii_records": int(non_ascii),
        "replacement_char_records": int(replacement_records),
        "possible_mojibake_records": int(mojibake_records),
        "control_char_records": int(control_records),
        "control_char_occurrences": int(control_occurrences),
        "decode_failures": int(decode_failures),
        "note": "No text was repaired, normalised or substituted.",
    }

    accounting = {
        "total_physical_records": int(total),
        "blank_records": int(blank_records),
        "decode_failures": int(decode_failures),
        "malformed_field_counts": int(malformed),
        "valid_records": int(valid_records),
        "average_fields_expected": len(EVENT_COLUMNS),
        "accounting_invariant": (
            blank_records + decode_failures + malformed + valid_records == total
        ),
        "expected_total_records": expected_total_records,
        "record_count_matches_expected": expected_total_records is None
        or total == int(expected_total_records),
    }

    activity = {
        "events_per_user": user_activity,
        "events_per_item": item_popularity,
        "events_per_pair": pair_repetition,
        "item_top_share": top_share_percent(item_lengths.tolist(), top_n=10),
        "artist_name_top_share": top_share_percent(artist_name_counts.values(), top_n=10),
        "artist_mbid_top_share": top_share_percent(artist_mbid_counts.values(), top_n=10),
        "item_coverage_points": coverage_points,
    }

    matrix = {
        "eligible_events": int(n_pair),
        "users": int(matrix_users),
        "items": int(matrix_items),
        "observed_pairs": int(distinct_pairs),
        "possible_pairs": int(possible_pairs),
        "density": float(density) if density is not None else None,
        "sparsity": float(sparsity) if sparsity is not None else None,
        "pairs_leq_events": bool(distinct_pairs <= n_pair),
        "pairs_leq_possible": bool(possible_pairs > 0 and distinct_pairs <= possible_pairs),
    }

    performance = {
        "elapsed_seconds": round(float(elapsed), 3),
        "records_per_second": round(total / elapsed, 1) if elapsed > 0 else None,
        "peak_rss_kb": _peak_rss_kb(),
        "buffer_capacity_records": int(capacity),
        "buffer_arrays": 10,
        "buffer_bytes_approx": int(capacity * 10 * 8),
        "sampling": "none - every published record is audited",
    }

    distinct_values_for_collision = max(
        distinct_records,
        distinct_items,
        distinct_pairs,
        int(n_trip),
        int(distinct_track_mbids),
    )
    performance["hash_collision_probability_bound"] = collision_probability(
        distinct_values_for_collision
    )
    performance["hash_collision_probability_poisson_approximation"] = (
        collision_probability_poisson(distinct_values_for_collision)
    )
    performance["hash_collision_assumptions"] = (
        "The upper bound assumes 64-bit hashes behave as independent uniform draws "
        "over 2**64 values. Python's salted hash is a pseudorandom function, not a "
        "cryptographic guarantee; the bound is a model-based estimate, not a proof "
        "about a specific process seed."
    )
    performance["largest_hash_set_values"] = int(distinct_values_for_collision)

    # ---- consistency checks ------------------------------------------------
    missing_arith = all(
        row["missing"] + row["nonmissing"] == valid_records for row in missing_rows
    )
    mbid_arith = (
        artist_mbid_present + (valid_records - artist_mbid_present) == valid_records
        and track_mbid_present + (valid_records - track_mbid_present) == valid_records
        and artist_mbid_valid + artist_mbid_invalid == artist_mbid_present
        and track_mbid_valid + track_mbid_invalid == track_mbid_present
    )
    timestamp_arith = ts_valid + ts_invalid + ts_blank == valid_records
    monthly_sum_ok = sum(month_values) == ts_valid
    yearly_sum_ok = sum(year_values) == ts_valid
    hourly_sum_ok = sum(hour_values) == ts_valid
    density_ok = (
        density is not None
        and 0.0 <= density <= 1.0
        and sparsity is not None
        and abs((density + sparsity) - 1.0) <= 1e-12
    )
    distinct_ok = (
        distinct_records <= n_rec
        and distinct_trips <= n_trip
        and distinct_pairs <= n_pair
        and distinct_items <= n_item
        and distinct_track_mbids <= n_tmb
        and distinct_matrix_items <= n_pair_item
    )
    identity_ok = (
        identity["artist_mbids_with_multiple_names"] <= identity["artist_mbids_group_count"]
        and identity["artist_names_with_multiple_mbids"] <= identity["artist_names_group_count"]
        and identity_items["items_with_multiple_track_mbids"]
        <= identity_items["items_with_track_mbid"]
    )
    matrix_ok = (
        matrix_users > 0
        and matrix_items > 0
        and matrix["observed_pairs"] <= matrix["eligible_events"]
        and matrix["pairs_leq_possible"]
        and density_ok
    )

    checks = {
        "record_count_matches_expected": accounting["record_count_matches_expected"],
        "accounting_invariant": accounting["accounting_invariant"],
        "source_unchanged": source_unchanged,
        "missing_rate_arithmetic": missing_arith,
        "mbid_accounting": mbid_arith,
        "timestamp_accounting": timestamp_arith,
        "monthly_counts_sum": monthly_sum_ok,
        "yearly_counts_sum": yearly_sum_ok,
        "hourly_counts_sum": hourly_sum_ok,
        "distinct_counts_bounded": distinct_ok,
        "identity_counts_bounded": identity_ok,
        "matrix_consistency": matrix_ok,
        "density_sparsity_complement": density_ok,
    }

    measurement_exactness = {
        "exact": [
            "accounting.*",
            "missing_values.*",
            "mbid_validation.present/blank/valid_format/invalid_format counts",
            "timestamps.valid/invalid/blank/min/max and all distributions",
            "encoding.*",
            "catalog.distinct_users",
            "catalog.distinct_artist_names",
            "catalog.distinct_artist_mbids",
            "catalog.events_* / interaction_events / user_item_timestamp_events",
            "identity_consistency.artist_mbids_*",
            "identity_consistency.artist_names_*",
            "matrix.users",
            "activity.events_per_user",
            "activity.artist_name_top_share",
            "activity.artist_mbid_top_share",
            "checks.*",
        ],
        "hash_based": [
            "duplicates.* counts (hash candidates, then byte-level confirmed)",
            "catalog.distinct_track_mbids",
            "catalog.distinct_provisional_items",
            "catalog.distinct_observed_user_item_pairs",
            "identity_consistency.items_with_track_mbid",
            "identity_consistency.items_with_multiple_track_mbids",
            "identity_consistency.max_track_mbids_per_item",
            "matrix.items",
            "matrix.observed_pairs",
            "matrix.possible_pairs",
            "matrix.density",
            "matrix.sparsity",
            "activity.events_per_item",
            "activity.events_per_pair",
            "activity.item_top_share",
            "activity.item_coverage_points",
        ],
        "hash_space_bits": 64,
        "collision_probability_upper_bound": performance[
            "hash_collision_probability_bound"
        ],
        "note": (
            "Exact means counted directly or through bounded dictionaries/sets. "
            "Hash-based means compressed into 64-bit hashes; those figures are "
            "exact for the stored values and subject only to the stated collision "
            "bound. Derived ratios inherit the method of their inputs."
        ),
    }

    metrics = {
        "measurement_exactness": measurement_exactness,
        "accounting": accounting,
        "missing_values": {
            "total_records": int(valid_records),
            "columns": missing_rows,
            "by_column": missing_by_column,
        },
        "mbid_validation": mbid_validation,
        "timestamps": timestamps,
        "encoding": encoding,
        "duplicates": duplicates,
        "catalog": catalog,
        "identity_consistency": identity,
        "activity": activity,
        "matrix": matrix,
        "performance": performance,
        "checks": checks,
    }

    charts = {
        "missing_rates": {
            row["column"]: row["missing_rate_percent"] for row in missing_rows
        },
        "timestamp_monthly": {"months": month_list, "counts": month_values},
        "timestamp_yearly": {"years": year_list, "counts": year_values},
        "timestamp_hourly": {"hours": hours_sorted, "counts": hour_values},
        "user_activity_histogram": user_histogram,
        "item_frequency_histogram": item_histogram,
        "item_coverage_curve": curve,
        "item_coverage_points": coverage_points,
        "mbid_validity": {
            "artist": mbid_validation["artist"],
            "track": mbid_validation["track"],
        },
        "duplicate_summary": {
            "exact_duplicate_records": exact_duplicates,
            "repeated_user_item_timestamp_candidates": repeated_timestamp_candidates,
            "distinct_records": int(distinct_records),
            "distinct_user_item_timestamp": int(distinct_trips),
        },
        "encoding_summary": encoding,
        "identity_summary": identity,
        "matrix": matrix,
    }

    return AuditResult(
        metrics=metrics,
        charts=charts,
        elapsed_seconds=float(elapsed),
        observed_total_records=int(total),
        source_size_before=int(before.st_size),
        source_size_after=int(after.st_size),
        source_unchanged=source_unchanged,
        peak_rss_kb=performance["peak_rss_kb"],
    )


# ---------------------------------------------------------------------------
# Report assembly and CLI
# ---------------------------------------------------------------------------


def _overall_status(checks: dict[str, bool]) -> str:
    return "PASS" if all(bool(value) for value in checks.values()) else "REVIEW"


def build_report(
    result: AuditResult,
    *,
    data_dir: Path,
    event_path: Path,
    git_revision: str | None = None,
) -> dict[str, Any]:
    """Combine audit metrics with provenance metadata into a JSON-ready report."""
    all_checks = dict(result.metrics["checks"])
    overall = _overall_status(all_checks)
    report: dict[str, Any] = {
        "schema_version": SCRIPT_VERSION,
        "script_version": SCRIPT_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_revision": git_revision,
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "numpy": np.__version__,
        },
        "dataset": {
            "data_dir": str(data_dir),
            "event_file": str(event_path),
            "file_size_bytes": int(result.source_size_before),
            "documented_total_records": int(PUBLISHER_EVENT_LINES),
            "observed_total_records": int(result.observed_total_records),
            "published_unique_users": int(PUBLISHER_UNIQUE_USERS),
            "documented_collection_end": DOCUMENTED_COLLECTION_END,
            "verified_events_sha256_reference": VERIFIED_EVENTS_SHA256,
        },
        "metrics": result.metrics,
        "charts": result.charts,
        "checks": all_checks,
        "overall_status": overall,
        "limitations": [
            "Format and identity checks are syntactic only; MusicBrainz existence "
            "is not queried.",
            "Counts are classified as exact or hash-based in "
            "metrics.measurement_exactness. Hash-based figures are exact for the "
            "stored 64-bit values and carry a reported model-based collision bound.",
            "Provisional items are exact (artist_name, track_name) pairs, not "
            "permanent identities.",
            "Repeated user-item-timestamp events are candidates, not confirmed errors.",
            "The audit is read-only and does not clean, deduplicate, repair, impute "
            "or split the data.",
        ],
    }
    return to_jsonable(report)


def write_audit_report(report: dict[str, Any], output_path: Path, data_dir: Path) -> Path:
    """Validate the destination and write the JSON report outside the raw data."""
    safe_output = validate_output_path(output_path, data_dir)
    safe_output.parent.mkdir(parents=True, exist_ok=True)
    safe_output.write_text(
        json.dumps(to_jsonable(report), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return safe_output


def current_git_revision(project_root: Path) -> str | None:
    import subprocess  # noqa: PLC0415 - lightweight, only used by the CLI

    try:
        completed = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=project_root,
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if completed.returncode != 0:
        return None
    return completed.stdout.strip() or None


def build_parser() -> argparse.ArgumentParser:
    default_root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(
        description="Run a read-only full-dataset quality audit (Step 2.5)."
    )
    parser.add_argument("--project-root", type=Path, default=default_root)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT_PATH)
    parser.add_argument(
        "--expected-total-records", type=int, default=PUBLISHER_EVENT_LINES
    )
    parser.add_argument(
        "--no-total-check",
        action="store_true",
        help="do not require the observed record total to match the documented total",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    project_root = args.project_root.expanduser().resolve()
    data_dir = args.data_dir.expanduser()
    if not data_dir.is_absolute():
        data_dir = project_root / data_dir
    event_path = data_dir / EVENT_FILENAME
    output_path = args.output.expanduser()
    if not output_path.is_absolute():
        output_path = project_root / output_path

    expected = None if args.no_total_check else args.expected_total_records

    def _progress(done: int, total: int) -> None:
        if total:
            print(f"[INFO] {done:,}/{total:,} records ({100.0 * done / total:.1f}%)", flush=True)
        else:
            print(f"[INFO] {done:,} records", flush=True)

    try:
        result = audit_event_file(
            event_path,
            expected_total_records=expected,
            progress_callback=_progress,
        )
        report = build_report(
            result,
            data_dir=data_dir,
            event_path=event_path,
            git_revision=current_git_revision(project_root),
        )
        safe_output = write_audit_report(report, output_path, data_dir)
    except (AuditError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print(f"MusicMatch AI full-dataset quality audit v{SCRIPT_VERSION}")
    print(f"records: {result.observed_total_records:,}")
    print(f"overall status: {report['overall_status']}")
    print(f"elapsed: {result.elapsed_seconds:.2f}s")
    print(f"[INFO] report: {safe_output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
