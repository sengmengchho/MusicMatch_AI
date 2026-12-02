"""Streaming verification for the original Last.fm 1K dataset.

This module implements Step 2.3 verification only. It never modifies raw data.
The listening-event file is hashed and structurally checked in one bounded-memory
pass: MD5 and SHA-256 are updated from each binary record as it is read, while
physical records, field counts and a bounded sample are inspected.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

SCRIPT_VERSION = "1.0.0"

DATASET_NAME = "Last.fm 1K (lastfm-dataset-1K)"
SOURCE_URL = "https://zenodo.org/records/6090214"
DOI = "10.5281/zenodo.6090214"
CITATION = (
    "Celma, O. Last.fm Music Recommendation Dataset. "
    "Zenodo, DOI 10.5281/zenodo.6090214."
)
LICENSE_SUMMARY = (
    "Distributed with Last.fm permission for non-commercial use; reference the "
    "Last.fm webpage, credit O. Celma, and consult Last.fm API terms of service."
)

EVENT_COLUMNS = (
    "user_id",
    "timestamp",
    "artist_mbid",
    "artist_name",
    "track_mbid",
    "track_name",
)
EVENT_FILENAME = "userid-timestamp-artid-artname-traid-traname.tsv"
PROFILE_FILENAME = "userid-profile.tsv"
README_FILENAME = "README.txt"
REQUIRED_FILES = (README_FILENAME, PROFILE_FILENAME, EVENT_FILENAME)

PUBLISHER_EVENT_LINES = 19_150_868
PUBLISHER_UNIQUE_USERS = 992
PUBLISHER_FIELDS_PER_EVENT = 6
PUBLISHER_ARTISTS_WITH_MBID = 107_528
PUBLISHER_ARTISTS_WITHOUT_MBID = 69_420
PUBLISHER_MD5 = {
    EVENT_FILENAME: "64747b21563e3d2aa95751e0ddc46b68",
    PROFILE_FILENAME: "c53608b6b445db201098c1489ea497df",
}
PREVIOUS_SIZES_BYTES = {
    README_FILENAME: 2_235,
    PROFILE_FILENAME: 37_842,
    EVENT_FILENAME: 2_529_193_595,
}

CHUNK_SIZE_BYTES = 8 * 1024 * 1024
DEFAULT_SAMPLE_SIZE = 10_000
DIAGNOSTIC_LIMIT = 5
UTC_TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
POSSIBLE_MOJIBAKE_MARKERS = ("\ufffd", "Ã", "Â", "â€")
PROFILE_HEADER_TOKENS = ("userid", "#id", "gender", "age", "country", "signup", "registered")

ProgressCallback = Callable[[int, int], None]

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class VerificationConfig:
    """Paths and expected values used by a verification run."""

    project_root: Path
    data_dir: Path
    output_path: Path
    sample_size: int = DEFAULT_SAMPLE_SIZE
    expected_sizes_bytes: dict[str, int] = field(
        default_factory=lambda: dict(PREVIOUS_SIZES_BYTES)
    )
    expected_event_count: int | None = PUBLISHER_EVENT_LINES
    expected_unique_users: int | None = PUBLISHER_UNIQUE_USERS
    events_reference_md5: str | None = PUBLISHER_MD5[EVENT_FILENAME]
    profile_reference_md5: str | None = PUBLISHER_MD5[PROFILE_FILENAME]


def relative_path(path: Path, root: Path) -> str:
    """Return a repository-relative path, or only the name for external paths."""
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.name


def format_bytes(size: int) -> str:
    """Format a byte count as a compact human-readable string."""
    value = float(size)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024 or unit == "TiB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.2f} {unit}"
        value /= 1024
    raise AssertionError("unreachable")


def current_git_revision(root: Path) -> str | None:
    """Return the short Git revision when available, otherwise None."""
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode == 0:
        return result.stdout.strip() or None
    return None


def validate_output_path(output_path: Path, data_dir: Path) -> Path:
    """Resolve the report path and reject any path inside the raw dataset."""
    output = output_path.expanduser().resolve()
    data = data_dir.expanduser().resolve()
    if output == data or data in output.parents:
        raise ValueError("report output path must not be inside the raw dataset directory")
    for name in REQUIRED_FILES:
        if output == (data / name).resolve():
            raise ValueError("report output path must not overwrite a raw dataset file")
    if output.suffix.lower() != ".json":
        raise ValueError("report output path must end in .json")
    return output


def _new_md5() -> Any:
    try:
        return hashlib.md5(usedforsecurity=False)
    except TypeError:
        return hashlib.md5()


def compute_checksums(path: Path, chunk_size: int = CHUNK_SIZE_BYTES) -> tuple[str, str]:
    """Calculate MD5 and SHA-256 in one bounded-memory sequential scan."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    md5 = _new_md5()
    sha256 = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            md5.update(chunk)
            sha256.update(chunk)
    return md5.hexdigest(), sha256.hexdigest()


def compare_checksum(actual: str | None, expected: str | None) -> str:
    """Compare a measured digest with a reference digest."""
    if actual is None or expected is None:
        return "REFERENCE_NOT_AVAILABLE"
    if actual.strip().lower() == expected.strip().lower():
        return "MATCH"
    return "MISMATCH"


def is_valid_utc_timestamp(value: str) -> bool:
    """Return True only for the dataset's strict YYYY-MM-DDTHH:MM:SSZ format."""
    text = value.strip()
    if len(text) != 20:
        return False
    if (
        text[4] != "-"
        or text[7] != "-"
        or text[10] != "T"
        or text[13] != ":"
        or text[16] != ":"
        or text[19] != "Z"
    ):
        return False
    try:
        datetime.strptime(text, UTC_TIMESTAMP_FORMAT)
    except ValueError:
        return False
    return True


def _new_event_sample_state() -> dict[str, Any]:
    return {
        "records_examined": 0,
        "structurally_valid_records": 0,
        "strict_utf8_decode_failures": 0,
        "strict_utf8_decode_failure_lines": [],
        "timestamp_values_checked": 0,
        "timestamp_parse_failures": 0,
        "timestamp_parse_failure_lines": [],
        "blank_artist_mbid_records": 0,
        "blank_track_mbid_records": 0,
        "possible_text_anomaly_records": 0,
        "possible_text_anomaly_lines": [],
    }


def inspect_event_sample_record(
    line_number: int, record: bytes, state: dict[str, Any]
) -> None:
    """Inspect one bounded sample record without retaining raw record content."""
    state["records_examined"] += 1
    fields = record.split(b"\t")

    try:
        decoded = record.decode("utf-8")
    except UnicodeDecodeError:
        state["strict_utf8_decode_failures"] += 1
        if len(state["strict_utf8_decode_failure_lines"]) < DIAGNOSTIC_LIMIT:
            state["strict_utf8_decode_failure_lines"].append(line_number)
        decoded = None

    if decoded is not None and any(marker in decoded for marker in POSSIBLE_MOJIBAKE_MARKERS):
        state["possible_text_anomaly_records"] += 1
        if len(state["possible_text_anomaly_lines"]) < DIAGNOSTIC_LIMIT:
            state["possible_text_anomaly_lines"].append(line_number)

    if len(fields) != 6:
        return

    state["structurally_valid_records"] += 1
    if not fields[2].strip():
        state["blank_artist_mbid_records"] += 1
    if not fields[4].strip():
        state["blank_track_mbid_records"] += 1

    try:
        timestamp = fields[1].decode("utf-8")
    except UnicodeDecodeError:
        state["timestamp_values_checked"] += 1
        state["timestamp_parse_failures"] += 1
        if len(state["timestamp_parse_failure_lines"]) < DIAGNOSTIC_LIMIT:
            state["timestamp_parse_failure_lines"].append(line_number)
        return

    state["timestamp_values_checked"] += 1
    if not is_valid_utc_timestamp(timestamp):
        state["timestamp_parse_failures"] += 1
        if len(state["timestamp_parse_failure_lines"]) < DIAGNOSTIC_LIMIT:
            state["timestamp_parse_failure_lines"].append(line_number)


def scan_events_file(
    path: Path,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
    progress_callback: ProgressCallback | None = None,
) -> dict[str, Any]:
    """Hash and structurally scan the events file in one streaming pass."""
    if sample_size < 0:
        raise ValueError("sample_size must be non-negative")

    total_bytes = path.stat().st_size
    md5 = _new_md5()
    sha256 = hashlib.sha256()
    sample = _new_event_sample_state()
    counts = {
        "total_records": 0,
        "blank_records": 0,
        "valid_six_field_records": 0,
        "too_few_field_records": 0,
        "too_many_field_records": 0,
    }
    field_count_examples: list[dict[str, int]] = []
    user_ids: set[bytes] = set()
    bytes_read = 0

    with path.open("rb") as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            bytes_read += len(raw_line)
            md5.update(raw_line)
            sha256.update(raw_line)

            record = raw_line.rstrip(b"\r\n")
            counts["total_records"] += 1

            if not record.strip():
                counts["blank_records"] += 1
            else:
                fields = record.split(b"\t")
                field_count = len(fields)
                if field_count == 6:
                    counts["valid_six_field_records"] += 1
                    user_ids.add(fields[0])
                elif field_count < 6:
                    counts["too_few_field_records"] += 1
                    if len(field_count_examples) < DIAGNOSTIC_LIMIT:
                        field_count_examples.append(
                            {"line_number": line_number, "field_count": field_count}
                        )
                else:
                    counts["too_many_field_records"] += 1
                    if len(field_count_examples) < DIAGNOSTIC_LIMIT:
                        field_count_examples.append(
                            {"line_number": line_number, "field_count": field_count}
                        )

            if counts["total_records"] <= sample_size:
                inspect_event_sample_record(line_number, record, sample)

            if progress_callback is not None:
                progress_callback(bytes_read, total_bytes)

    if progress_callback is not None:
        progress_callback(total_bytes, total_bytes)

    accounted_records = sum(
        counts[key]
        for key in (
            "blank_records",
            "valid_six_field_records",
            "too_few_field_records",
            "too_many_field_records",
        )
    )
    counts["accounted_records"] = accounted_records
    counts["accounting_invariant_passed"] = accounted_records == counts["total_records"]

    return {
        "md5": md5.hexdigest(),
        "sha256": sha256.hexdigest(),
        "bytes_scanned": bytes_read,
        "counts": counts,
        "unique_users": len(user_ids),
        "field_count_examples": field_count_examples,
        "sample": sample,
    }


def scan_profile_file(path: Path) -> dict[str, Any]:
    """Hash and structurally inspect the small profile file without showing records."""
    md5 = _new_md5()
    sha256 = hashlib.sha256()
    counts = {
        "total_records": 0,
        "blank_records": 0,
        "valid_five_field_records": 0,
        "other_field_count_records": 0,
    }
    first_nonblank_fields: list[str] | None = None
    header_present = False
    header_field_names: list[str] = []

    with path.open("rb") as handle:
        for raw_line in handle:
            md5.update(raw_line)
            sha256.update(raw_line)
            record = raw_line.rstrip(b"\r\n")
            counts["total_records"] += 1
            if not record.strip():
                counts["blank_records"] += 1
                continue

            fields = record.split(b"\t")
            if len(fields) == 5:
                counts["valid_five_field_records"] += 1
            else:
                counts["other_field_count_records"] += 1

            if first_nonblank_fields is None:
                first_nonblank_fields = [
                    part.strip().decode("utf-8", errors="ignore").lower()
                    for part in fields
                ]
                header_present = any(
                    token in first_nonblank_fields for token in PROFILE_HEADER_TOKENS
                )
                if header_present:
                    header_field_names = list(first_nonblank_fields)

    return {
        "md5": md5.hexdigest(),
        "sha256": sha256.hexdigest(),
        "counts": counts,
        "header_present": header_present,
        "header_field_names": header_field_names,
        "expected_fields": 5,
    }


def inspect_file(path: Path, expected_size: int | None, root: Path) -> dict[str, Any]:
    """Record existence, regular-file status, readability and size without modifying it."""
    exists = path.is_file()
    size: int | None = None
    readable = False
    if exists:
        size = path.stat().st_size
        try:
            with path.open("rb") as handle:
                handle.read(0)
            readable = True
        except OSError:
            readable = False

    if expected_size is None:
        size_status = "REFERENCE_NOT_AVAILABLE"
    elif size == expected_size:
        size_status = "MATCH"
    else:
        size_status = "MISMATCH"

    return {
        "relative_path": relative_path(path, root),
        "exists": exists,
        "is_regular_file": exists,
        "readable": readable,
        "size_bytes": size,
        "human_readable_size": format_bytes(size) if size is not None else None,
        "previous_size_bytes": expected_size,
        "size_comparison": size_status,
        "status": "PASS" if exists and readable and size_status != "MISMATCH" else "FAIL",
    }


def _make_progress_logger() -> ProgressCallback:
    state = {"next_report": 0}

    def report(bytes_read: int, total_bytes: int) -> None:
        step = max(256 * 1024 * 1024, total_bytes // 20)
        if bytes_read >= state["next_report"] or bytes_read == total_bytes:
            percent = 100.0 if total_bytes == 0 else min(100.0, bytes_read * 100 / total_bytes)
            logger.info(
                "events scan progress: %s / %s (%.1f%%)",
                format_bytes(bytes_read),
                format_bytes(total_bytes),
                percent,
            )
            state["next_report"] = bytes_read + step

    return report


def _add_check(
    checks: list[dict[str, str]],
    warnings: list[str],
    failed_checks: list[str],
    name: str,
    status: str,
    detail: str,
) -> None:
    checks.append({"name": name, "status": status, "detail": detail})
    if status == "WARNING":
        warnings.append(f"{name}: {detail}")
    elif status == "FAIL":
        failed_checks.append(f"{name}: {detail}")


def run_verification(config: VerificationConfig) -> dict[str, Any]:
    """Run all Step 2.3 checks and return a structured, JSON-serializable report."""
    if config.sample_size < 0:
        raise ValueError("sample_size must be non-negative")
    output_path = validate_output_path(config.output_path, config.data_dir)
    started = time.perf_counter()
    timestamp_utc = datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )

    checks: list[dict[str, str]] = []
    warnings: list[str] = []
    failed_checks: list[str] = []
    inventory: dict[str, dict[str, Any]] = {}
    integrity: dict[str, dict[str, Any]] = {}
    events_result: dict[str, Any] | None = None
    profile_result: dict[str, Any] | None = None

    paths = {name: config.data_dir / name for name in REQUIRED_FILES}
    for name in REQUIRED_FILES:
        expected_size = config.expected_sizes_bytes.get(name)
        item = inspect_file(paths[name], expected_size, config.project_root)
        inventory[name] = item
        if item["status"] == "FAIL":
            _add_check(
                checks,
                warnings,
                failed_checks,
                f"file inventory: {name}",
                "FAIL",
                "missing, unreadable, not regular, or size differs from previous measurement",
            )
        else:
            _add_check(
                checks,
                warnings,
                failed_checks,
                f"file inventory: {name}",
                "PASS",
                f"{item['size_bytes']} bytes; readable",
            )

    if inventory[EVENT_FILENAME]["readable"]:
        logger.info("Scanning listening-event file with combined hash/structure pass")
        events_result = scan_events_file(
            paths[EVENT_FILENAME],
            sample_size=config.sample_size,
            progress_callback=_make_progress_logger(),
        )
    else:
        events_result = {
            "md5": None,
            "sha256": None,
            "bytes_scanned": None,
            "counts": {
                "total_records": None,
                "blank_records": None,
                "valid_six_field_records": None,
                "too_few_field_records": None,
                "too_many_field_records": None,
                "accounted_records": None,
                "accounting_invariant_passed": None,
            },
            "unique_users": None,
            "field_count_examples": [],
            "sample": {},
        }

    if inventory[PROFILE_FILENAME]["readable"]:
        profile_result = scan_profile_file(paths[PROFILE_FILENAME])
    else:
        profile_result = {
            "md5": None,
            "sha256": None,
            "counts": {
                "total_records": None,
                "blank_records": None,
                "valid_five_field_records": None,
                "other_field_count_records": None,
            },
            "header_present": None,
            "header_field_names": [],
            "expected_fields": 5,
        }

    if inventory[README_FILENAME]["readable"]:
        readme_md5, readme_sha256 = compute_checksums(paths[README_FILENAME])
    else:
        readme_md5, readme_sha256 = None, None

    for name, measured_md5, measured_sha256, reference_md5 in (
        (
            EVENT_FILENAME,
            events_result["md5"],
            events_result["sha256"],
            config.events_reference_md5,
        ),
        (
            PROFILE_FILENAME,
            profile_result["md5"],
            profile_result["sha256"],
            config.profile_reference_md5,
        ),
        (README_FILENAME, readme_md5, readme_sha256, None),
    ):
        comparison = compare_checksum(measured_md5, reference_md5)
        integrity[name] = {
            "md5": measured_md5,
            "sha256": measured_sha256,
            "publisher_reference_md5": reference_md5,
            "publisher_reference_sha256": None,
            "md5_comparison": comparison,
        }
        if comparison == "MISMATCH":
            _add_check(
                checks,
                warnings,
                failed_checks,
                f"MD5 integrity: {name}",
                "FAIL",
                f"expected {reference_md5}, measured {measured_md5}",
            )
        elif comparison == "MATCH":
            _add_check(
                checks,
                warnings,
                failed_checks,
                f"MD5 integrity: {name}",
                "PASS",
                f"measured MD5 matches reference {reference_md5}",
            )
        else:
            _add_check(
                checks,
                warnings,
                failed_checks,
                f"MD5 integrity: {name}",
                "WARNING",
                "no trusted publisher MD5 reference; local fingerprint recorded",
            )

    event_counts = events_result["counts"]
    total_records = event_counts["total_records"]
    if config.expected_event_count is None:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "publisher event count",
            "WARNING",
            "no expected event count supplied",
        )
    elif total_records == config.expected_event_count:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "publisher event count",
            "PASS",
            f"measured {total_records:,} records",
        )
    else:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "publisher event count",
            "FAIL",
            f"expected {config.expected_event_count:,}, measured "
            f"{total_records if total_records is not None else 'NOT_VERIFIED'}",
        )

    invariant_passed = event_counts["accounting_invariant_passed"]
    if invariant_passed is True:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "event-record accounting invariant",
            "PASS",
            "total = blank + six-field + too-few + too-many",
        )
    else:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "event-record accounting invariant",
            "FAIL",
            "record categories do not sum to total records",
        )

    malformed = (event_counts["too_few_field_records"] or 0) + (
        event_counts["too_many_field_records"] or 0
    )
    if malformed:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "event field-count anomalies",
            "WARNING",
            f"{malformed} full-file records did not have exactly six fields",
        )
    else:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "event field-count anomalies",
            "PASS",
            "all full-file records had exactly six fields",
        )

    sample = events_result["sample"]
    decode_failures = sample.get("strict_utf8_decode_failures", 0)
    if decode_failures:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "sample UTF-8 decoding",
            "WARNING",
            f"{decode_failures} sample records failed strict UTF-8 decoding",
        )
    else:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "sample UTF-8 decoding",
            "PASS",
            f"{sample.get('records_examined', 0)} sample records decoded strictly",
        )

    timestamp_failures = sample.get("timestamp_parse_failures", 0)
    if timestamp_failures:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "sample UTC timestamp parsing",
            "WARNING",
            f"{timestamp_failures} sample timestamps did not match "
            f"{UTC_TIMESTAMP_FORMAT}",
        )
    else:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "sample UTC timestamp parsing",
            "PASS",
            f"{sample.get('timestamp_values_checked', 0)} sample timestamps parsed",
        )

    text_anomalies = sample.get("possible_text_anomaly_records", 0)
    if text_anomalies:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "sample text-encoding anomaly markers",
            "WARNING",
            f"{text_anomalies} sample records contained possible mojibake markers",
        )
    else:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "sample text-encoding anomaly markers",
            "PASS",
            "no common mojibake markers detected in the sample",
        )

    unique_users = events_result["unique_users"]
    if config.expected_unique_users is None:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "unique-user recount",
            "WARNING",
            "no expected unique-user count supplied",
        )
    elif unique_users == config.expected_unique_users:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "unique-user recount",
            "PASS",
            f"measured {unique_users:,} unique first-field IDs",
        )
    else:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "unique-user recount",
            "WARNING",
            f"expected {config.expected_unique_users:,}, measured "
            f"{unique_users if unique_users is not None else 'NOT_VERIFIED'}",
        )

    if profile_result["header_present"] is True:
        header_names = ", ".join(profile_result["header_field_names"])
        _add_check(
            checks,
            warnings,
            failed_checks,
            "profile header inspection",
            "PASS",
            f"header detected: {header_names}",
        )
    elif profile_result["header_present"] is False:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "profile header inspection",
            "PASS",
            "no header detected in the first nonblank profile record",
        )
    else:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "profile header inspection",
            "WARNING",
            "profile file was not readable",
        )

    profile_other = profile_result["counts"]["other_field_count_records"]
    if profile_other is None or profile_other == 0:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "profile five-field structure",
            "PASS" if profile_other == 0 else "WARNING",
            "all nonblank profile records had five fields"
            if profile_other == 0
            else "profile structure not verified",
        )
    else:
        _add_check(
            checks,
            warnings,
            failed_checks,
            "profile five-field structure",
            "WARNING",
            f"{profile_other} profile records did not have exactly five fields",
        )

    overall_status = "FAIL" if failed_checks else "PASS"
    duration = time.perf_counter() - started

    return {
        "schema_version": "1.0",
        "verification_timestamp_utc": timestamp_utc,
        "dataset": {
            "name": DATASET_NAME,
            "source_url": SOURCE_URL,
            "doi": DOI,
            "citation": CITATION,
            "license_summary": LICENSE_SUMMARY,
        },
        "script": {
            "version": SCRIPT_VERSION,
            "module": "ml.data_collection.verify_dataset",
            "git_revision": current_git_revision(config.project_root),
        },
        "paths": {
            "project_root": ".",
            "data_dir": relative_path(config.data_dir, config.project_root),
            "report_output": relative_path(output_path, config.project_root),
        },
        "expected_values_used": {
            "event_count": config.expected_event_count,
            "unique_users": config.expected_unique_users,
            "events_md5_reference": config.events_reference_md5,
            "profile_md5_reference": config.profile_reference_md5,
            "previous_sizes_bytes": dict(config.expected_sizes_bytes),
        },
        "publisher_reported": {
            "event_lines": PUBLISHER_EVENT_LINES,
            "unique_users": PUBLISHER_UNIQUE_USERS,
            "fields_per_event": PUBLISHER_FIELDS_PER_EVENT,
            "artists_with_mbid": PUBLISHER_ARTISTS_WITH_MBID,
            "artists_without_mbid": PUBLISHER_ARTISTS_WITHOUT_MBID,
            "reference_md5": dict(PUBLISHER_MD5),
        },
        "event_columns": list(EVENT_COLUMNS),
        "file_inventory": inventory,
        "integrity": integrity,
        "events": events_result,
        "profile": profile_result,
        "sample_inspection": {
            "sample_size_requested": config.sample_size,
            "scope": "sample-only observation; not a full-dataset statistic",
            "timestamp_format_expected": UTC_TIMESTAMP_FORMAT,
        },
        "checks": checks,
        "warnings": warnings,
        "failed_checks": failed_checks,
        "execution": {
            "duration_seconds": round(duration, 3),
            "overall_status": overall_status,
        },
        "overall_status": overall_status,
    }


def write_report(report: dict[str, Any], output_path: Path) -> Path:
    """Write the generated report as UTF-8 JSON."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return output_path


def print_report_summary(report: dict[str, Any]) -> None:
    """Print concise PASS/FAIL/WARNING results without raw record content."""
    print(f"MusicMatch AI dataset verification v{report['script']['version']}")
    print(f"Dataset: {report['dataset']['name']}")
    for check in report["checks"]:
        print(f"[{check['status']}] {check['name']}: {check['detail']}")
    events = report["events"]["counts"]
    print(
        "[INFO] event records: "
        f"total={events['total_records']}, "
        f"six_field={events['valid_six_field_records']}, "
        f"blank={events['blank_records']}, "
        f"too_few={events['too_few_field_records']}, "
        f"too_many={events['too_many_field_records']}"
    )
    print(f"[INFO] report: {report['paths']['report_output']}")
    print(f"[INFO] elapsed: {report['execution']['duration_seconds']} seconds")
    print(f"OVERALL: {report['overall_status']}")


def _nonnegative_int(value: str) -> int:
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be non-negative")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify the original Last.fm 1K dataset without modifying it."
    )
    default_root = Path(__file__).resolve().parents[2]
    parser.add_argument("--project-root", type=Path, default=default_root)
    parser.add_argument(
        "--data-dir", type=Path, default=Path("data/raw/lastfm-dataset-1K")
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("artifacts/metrics/dataset_verification.json"),
    )
    parser.add_argument("--sample-size", type=_nonnegative_int, default=DEFAULT_SAMPLE_SIZE)
    parser.add_argument("--expected-event-count", type=int, default=PUBLISHER_EVENT_LINES)
    parser.add_argument("--expected-unique-users", type=int, default=PUBLISHER_UNIQUE_USERS)
    parser.add_argument("--events-md5-reference", default=PUBLISHER_MD5[EVENT_FILENAME])
    parser.add_argument("--profile-md5-reference", default=PUBLISHER_MD5[PROFILE_FILENAME])
    parser.add_argument(
        "--expected-events-size", type=int, default=PREVIOUS_SIZES_BYTES[EVENT_FILENAME]
    )
    parser.add_argument(
        "--expected-profile-size", type=int, default=PREVIOUS_SIZES_BYTES[PROFILE_FILENAME]
    )
    parser.add_argument(
        "--expected-readme-size", type=int, default=PREVIOUS_SIZES_BYTES[README_FILENAME]
    )
    parser.add_argument("--quiet", action="store_true", help="suppress progress logging")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.WARNING if args.quiet else logging.INFO,
        format="%(message)s",
        force=True,
    )

    project_root = args.project_root.expanduser().resolve()
    data_dir = args.data_dir.expanduser()
    if not data_dir.is_absolute():
        data_dir = project_root / data_dir
    output_path = args.output.expanduser()
    if not output_path.is_absolute():
        output_path = project_root / output_path

    config = VerificationConfig(
        project_root=project_root,
        data_dir=data_dir,
        output_path=output_path,
        sample_size=args.sample_size,
        expected_sizes_bytes={
            README_FILENAME: args.expected_readme_size,
            PROFILE_FILENAME: args.expected_profile_size,
            EVENT_FILENAME: args.expected_events_size,
        },
        expected_event_count=args.expected_event_count,
        expected_unique_users=args.expected_unique_users,
        events_reference_md5=args.events_md5_reference,
        profile_reference_md5=args.profile_md5_reference,
    )

    try:
        report = run_verification(config)
        safe_output = validate_output_path(output_path, data_dir)
        write_report(report, safe_output)
    except (ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print_report_summary(report)
    return 0 if report["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
