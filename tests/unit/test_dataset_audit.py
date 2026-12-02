"""Deterministic unit tests for the Step 2.5 full-dataset quality audit.

Every fixture is a small synthetic file. The real 2.36 GiB dataset is never
opened by these tests, and no test depends on the generated artifact report.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from ml.data_collection import audit_dataset as audit

VALID_TS = "2009-04-08T01:57:47Z"
UUID_A = "f1b1cf71-bd35-4e99-8624-24a6e15f133a"
UUID_B = "a7f7df4a-77d8-4f12-8acd-5c60c93f4de8"
UUID_C = "6cc252d0-3f42-4fd3-a70f-c8ff8b693aa4"


def record(
    user: str = "user_000001",
    timestamp: str = VALID_TS,
    artist_mbid: str = UUID_A,
    artist_name: str = "Artist A",
    track_mbid: str = UUID_C,
    track_name: str = "Song A",
) -> str:
    return "\t".join(
        (user, timestamp, artist_mbid, artist_name, track_mbid, track_name)
    )


def write_lines(tmp_path: Path, lines: list[str], name: str = "events.tsv") -> Path:
    path = tmp_path / name
    path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
    return path


def write_bytes(tmp_path: Path, chunks: list[bytes], name: str = "events.tsv") -> Path:
    path = tmp_path / name
    path.write_bytes(b"".join(chunks))
    return path


def run(
    path: Path,
    expected_total: int | None = None,
    capacity: int | None = None,
) -> audit.AuditResult:
    total = expected_total
    if total is None:
        total = sum(1 for _ in path.open("rb"))
    return audit.audit_event_file(
        path,
        expected_total_records=total,
        capacity=capacity if capacity is not None else total + 4,
    )


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------


def test_is_blank_distinguishes_empty_and_whitespace() -> None:
    assert audit.is_blank("")
    assert audit.is_blank("   ")
    assert audit.is_blank("\t")
    assert not audit.is_blank("x")


def test_uuid_shape_validation() -> None:
    assert audit.is_uuid(UUID_A)
    assert audit.is_uuid("AABBCCDD-EEFF-0011-2233-445566778899")
    assert not audit.is_uuid("")
    assert not audit.is_uuid(UUID_A + "0")
    assert not audit.is_uuid(UUID_A.replace("-", ""))
    assert not audit.is_uuid("not-a-uuid")


def test_timestamp_parser_accepts_valid_values() -> None:
    assert audit.parse_timestamp(VALID_TS) == (2009, 4, 8, 1, 57, 47)


@pytest.mark.parametrize(
    "value",
    [
        " 2009-04-08T01:57:47Z",
        "2009-04-08 01:57:47Z",
        "2009-13-08T01:57:47Z",
        "2009-02-30T01:57:47Z",
        "2009-04-08T24:57:47Z",
        "2009-04-08T01:60:47Z",
        "2009-04-08T01:57:60Z",
        "2009-04-08T01:57:47",
        "",
        "not-a-timestamp",
    ],
)
def test_timestamp_parser_rejects_invalid_values(value: str) -> None:
    assert audit.parse_timestamp(value) is None


def test_sorted_distinct_count_and_run_lengths() -> None:
    values = np.array([3, 1, 3, 2, 2, 2], dtype=np.int64)
    assert audit.sorted_distinct_count(values) == 3
    assert np.all(np.diff(values) >= 0)
    lengths = audit.run_lengths(values)
    assert lengths.tolist() == [1, 3, 2]


def test_describe_counts_handles_empty_and_values() -> None:
    empty = audit.describe_counts([])
    assert empty["count"] == 0 and empty["mean"] is None
    described = audit.describe_counts([1, 2, 3, 4])
    assert described["count"] == 4
    assert described["total"] == 10
    assert described["min"] == 1 and described["max"] == 4


def test_log_histogram_excludes_non_positive() -> None:
    histogram = audit.log_histogram([0, 0, 1, 2, 2, 5])
    assert sum(histogram["counts"]) == 4
    assert histogram["edges"][0] <= 1
    assert histogram["edges"][-1] >= 5


def test_cumulative_coverage_points() -> None:
    points = audit.cumulative_coverage_points(
        np.array([1, 2, 3, 4], dtype=np.int64), fractions=(0.25, 0.5)
    )
    assert points[0]["k"] == 1
    assert points[0]["coverage_percent"] == pytest.approx(40.0)
    assert points[1]["k"] == 2
    assert points[1]["coverage_percent"] == pytest.approx(70.0)


def test_coverage_curve_reaches_full_total() -> None:
    curve = audit.coverage_curve(np.array([1, 1, 2, 4], dtype=np.int64))
    assert curve["cumulative_percent"][-1] == pytest.approx(100.0)
    assert curve["rank_fraction"][-1] == pytest.approx(1.0)


def test_top_share_percent() -> None:
    summary = audit.top_share_percent([5, 3, 2], top_n=2)
    assert summary["top_counts"] == [5, 3]
    assert summary["coverage_percent"] == pytest.approx(80.0)


def test_collision_probability_upper_bound_and_approximation() -> None:
    assert audit.collision_probability(0) == 0.0
    assert audit.collision_probability(1) == 0.0
    n = 19_150_868
    bound = audit.collision_probability(n)
    approximation = audit.collision_probability_poisson(n)
    assert bound == pytest.approx(n * (n - 1) / (2 * 2**64))
    assert 0.0 < approximation <= bound
    assert bound < 1e-4


def test_duplicate_line_groups_preserve_original_lines() -> None:
    values = np.array([5, 1, 5, 9, 1, 5], dtype=np.int64)
    lines = np.array([10, 20, 30, 40, 50, 60], dtype=np.int32)
    groups = audit.duplicate_line_groups(values, lines)
    assert groups == [[20, 50], [10, 30, 60]]


def test_confirm_duplicate_candidates_reports_fields_without_values(tmp_path: Path) -> None:
    first = record()
    second = record(track_mbid=UUID_B)  # same user/item/timestamp, different track_mbid
    path = write_lines(tmp_path, [first, first, second])
    result = audit.confirm_duplicate_candidates(path, [[1, 2]], [[2, 3]])
    assert result["record_groups"][0]["byte_identical"] is True
    assert result["record_groups"][0]["differing_fields"] == []
    assert result["trip_groups"][0]["key_fields_identical"] is True
    assert result["trip_groups"][0]["differing_fields"] == ["track_mbid"]
    assert result["confirmed_exact_duplicate_records"] == 1
    assert result["confirmed_repeated_user_item_timestamp_candidates"] == 1
    assert "user_000001" not in json.dumps(result)


def test_item_track_mbid_consistency_counts_multiples() -> None:
    items = np.array([10, 10, 10, 20], dtype=np.int64)
    tracks = np.array([100, 200, 100, 300], dtype=np.int64)
    result = audit.item_track_mbid_consistency(items, tracks)
    assert result["items_with_track_mbid"] == 2
    assert result["items_with_multiple_track_mbids"] == 1
    assert result["max_track_mbids_per_item"] == 2


# ---------------------------------------------------------------------------
# Streaming accounting
# ---------------------------------------------------------------------------


def test_accounting_counts_blank_decode_malformed_and_valid(tmp_path: Path) -> None:
    path = write_bytes(
        tmp_path,
        [
            (record() + "\n").encode(),
            (record(user="user_000002") + "\n").encode(),
            b"\n",  # blank physical record
            b"\xff\xfe\x00broken\n",  # invalid UTF-8
            b"only\tthree\tfields\n",  # malformed field count
        ],
    )
    result = run(path)
    accounting = result.metrics["accounting"]
    assert accounting["total_physical_records"] == 5
    assert accounting["blank_records"] == 1
    assert accounting["decode_failures"] == 1
    assert accounting["malformed_field_counts"] == 1
    assert accounting["valid_records"] == 2
    assert accounting["accounting_invariant"] is True
    assert result.metrics["checks"]["accounting_invariant"] is True


def test_missing_empty_whitespace_and_invalid(tmp_path: Path) -> None:
    lines = [
        record(artist_mbid="", artist_name="   ", track_mbid=""),  # blank fields
        record(artist_mbid="bad-mbid", user="not-a-user", track_mbid="also-bad"),
        record(),
    ]
    path = write_lines(tmp_path, lines)
    columns = {
        row["column"]: row
        for row in run(path).metrics["missing_values"]["columns"]
    }
    assert columns["artist_mbid"]["empty"] == 1
    assert columns["artist_mbid"]["invalid_format"] == 1
    assert columns["artist_name"]["whitespace_only"] == 1
    assert columns["track_mbid"]["empty"] == 1
    assert columns["track_mbid"]["invalid_format"] == 1
    assert columns["user_id"]["invalid_format"] == 1
    assert columns["artist_mbid"]["missing"] == 1
    assert columns["artist_mbid"]["nonmissing"] == 2


def test_missing_arithmetic_is_consistent(tmp_path: Path) -> None:
    path = write_lines(tmp_path, [record(), record(track_mbid=""), record(timestamp="")])
    metrics = run(path).metrics
    total = metrics["missing_values"]["total_records"]
    for row in metrics["missing_values"]["columns"]:
        assert row["missing"] + row["nonmissing"] == total
    assert metrics["checks"]["missing_rate_arithmetic"] is True


def test_mbid_validity_accounting(tmp_path: Path) -> None:
    lines = [
        record(artist_mbid=UUID_A, track_mbid=UUID_C),
        record(artist_mbid="", track_mbid=""),
        record(artist_mbid="bad-artist", track_mbid="bad-track"),
    ]
    path = write_lines(tmp_path, lines)
    mbid = run(path).metrics["mbid_validation"]
    assert mbid["artist"]["present"] == 2
    assert mbid["artist"]["blank"] == 1
    assert mbid["artist"]["valid_format"] == 1
    assert mbid["artist"]["invalid_format"] == 1
    assert mbid["artist"]["distinct_present"] == 2
    assert mbid["track"]["present"] == 2
    assert mbid["track"]["valid_format"] == 1
    assert mbid["track"]["invalid_format"] == 1
    assert run(path).metrics["checks"]["mbid_accounting"] is True


# ---------------------------------------------------------------------------
# Timestamps
# ---------------------------------------------------------------------------


def test_timestamp_range_distribution_and_documented_end(tmp_path: Path) -> None:
    lines = [
        record(timestamp="2009-05-04T23:08:57Z"),
        record(timestamp="2009-05-06T00:00:00Z"),
        record(timestamp="2009-06-19T18:06:06Z"),
        record(timestamp="bad-timestamp"),
        record(timestamp=""),
    ]
    path = write_lines(tmp_path, lines)
    stamps = run(path).metrics["timestamps"]
    assert stamps["valid"] == 3
    assert stamps["invalid"] == 1
    assert stamps["blank"] == 1
    assert stamps["min"] == "2009-05-04T23:08:57Z"
    assert stamps["max"] == "2009-06-19T18:06:06Z"
    assert sum(item["count"] for item in stamps["monthly_counts"]) == 3
    assert sum(item["count"] for item in stamps["hourly_counts"]) == 3
    investigation = stamps["documented_end_investigation"]
    assert investigation["events_after_documented_end_date"] == 2
    assert investigation["events_after_documented_end_eod"] == 2


def test_timestamp_monthly_and_hourly_keys_are_complete(tmp_path: Path) -> None:
    path = write_lines(tmp_path, [record(timestamp="2009-04-08T01:57:47Z")])
    stamps = run(path).metrics["timestamps"]
    months = [item["month"] for item in stamps["monthly_counts"]]
    hours = [item["hour"] for item in stamps["hourly_counts"]]
    assert months == ["2009-04"]
    assert hours == [f"{hour:02d}" for hour in range(24)]
    assert stamps["hourly_counts"][1]["count"] == 1


# ---------------------------------------------------------------------------
# Duplicates
# ---------------------------------------------------------------------------


def test_exact_duplicate_detection(tmp_path: Path) -> None:
    duplicate = record()
    lines = [duplicate, duplicate, duplicate, record(track_name="Song B")]
    path = write_lines(tmp_path, lines)
    duplicates = run(path).metrics["duplicates"]
    assert duplicates["valid_records"] == 4
    assert duplicates["distinct_records"] == 2
    assert duplicates["exact_duplicate_records"] == 2
    assert duplicates["exact_duplicate_groups"] == 1
    assert duplicates["max_exact_multiplicity"] == 3


def test_repeated_user_item_timestamp_candidates(tmp_path: Path) -> None:
    same = record()
    lines = [
        same,
        same,  # same user, item and second
        record(timestamp="2009-04-08T01:57:48Z"),  # same user/item, new second
        record(user="user_000002"),  # different user
    ]
    path = write_lines(tmp_path, lines)
    duplicates = run(path).metrics["duplicates"]
    assert duplicates["user_item_timestamp_events"] == 4
    assert duplicates["distinct_user_item_timestamp"] == 3
    assert duplicates["repeated_user_item_timestamp_candidates"] == 1
    assert duplicates["distinct_user_item_pairs"] == 2


# ---------------------------------------------------------------------------
# Identity and catalog
# ---------------------------------------------------------------------------


def test_identity_multiple_names_and_mbids(tmp_path: Path) -> None:
    lines = [
        record(artist_mbid=UUID_A, artist_name="Name One"),
        record(artist_mbid=UUID_A, artist_name="Name Two"),
        record(artist_mbid=UUID_B, artist_name="Name One"),
    ]
    path = write_lines(tmp_path, lines)
    identity = run(path).metrics["identity_consistency"]
    assert identity["artist_mbids_with_multiple_names"] == 1
    assert identity["max_names_per_artist_mbid"] == 2
    assert identity["artist_names_with_multiple_mbids"] == 1
    assert identity["max_mbids_per_artist_name"] == 2


def test_item_multiple_track_mbids(tmp_path: Path) -> None:
    lines = [
        record(track_name="Song X", track_mbid=UUID_C),
        record(track_name="Song X", track_mbid=UUID_B),
        record(track_name="Song Y", track_mbid=UUID_C),
    ]
    path = write_lines(tmp_path, lines)
    identity = run(path).metrics["identity_consistency"]
    assert identity["items_with_track_mbid"] == 2
    assert identity["items_with_multiple_track_mbids"] == 1
    assert identity["max_track_mbids_per_item"] == 2


def test_catalog_and_matrix_density(tmp_path: Path) -> None:
    lines = [
        record(user="user_000001", artist_name="A", track_name="X"),
        record(user="user_000001", artist_name="A", track_name="X"),
        record(user="user_000002", artist_name="A", track_name="X"),
        record(user="user_000002", artist_name="B", track_name="Y"),
        record(user="", artist_name="C", track_name="Z"),  # no interaction
    ]
    path = write_lines(tmp_path, lines)
    metrics = run(path).metrics
    catalog = metrics["catalog"]
    matrix = metrics["matrix"]
    assert catalog["distinct_users"] == 2
    assert catalog["distinct_provisional_items"] == 3
    assert catalog["events_excluded_for_blank_names"] == 0
    assert matrix["users"] == 2
    assert matrix["items"] == 2
    assert matrix["observed_pairs"] == 3
    assert matrix["possible_pairs"] == 4
    assert matrix["density"] == pytest.approx(0.75)
    assert matrix["sparsity"] == pytest.approx(0.25)
    assert metrics["checks"]["matrix_consistency"] is True
    assert metrics["checks"]["density_sparsity_complement"] is True


def test_empty_events_file_is_safe(tmp_path: Path) -> None:
    path = write_bytes(tmp_path, [])
    result = run(path, expected_total=0)
    metrics = result.metrics
    assert metrics["accounting"]["total_physical_records"] == 0
    assert metrics["accounting"]["valid_records"] == 0
    assert metrics["matrix"]["density"] is None
    assert metrics["matrix"]["sparsity"] is None
    assert metrics["checks"]["accounting_invariant"] is True
    # Empty input has no matrix, so the matrix check is intentionally false.
    assert metrics["checks"]["matrix_consistency"] is False


# ---------------------------------------------------------------------------
# Encoding
# ---------------------------------------------------------------------------


def test_encoding_counters(tmp_path: Path) -> None:
    lines = [
        record(artist_name="Café"),  # non-ASCII but valid UTF-8
        record(artist_name="CafÃ©"),  # mojibake marker
        record(track_name="bad\x01control"),  # control character
        record(track_name="replacement\ufffd"),  # replacement character
    ]
    path = write_lines(tmp_path, lines)
    encoding = run(path).metrics["encoding"]
    assert encoding["non_ascii_records"] >= 3
    assert encoding["possible_mojibake_records"] == 2
    assert encoding["control_char_records"] == 1
    assert encoding["replacement_char_records"] == 1
    assert encoding["decode_failures"] == 0


def test_decode_failures_are_counted_not_replaced(tmp_path: Path) -> None:
    path = write_bytes(
        tmp_path,
        [(record() + "\n").encode(), b"user_1\t2009-01-01T00:00:00Z\t\xff\tA\t\tB\n"],
    )
    metrics = run(path).metrics
    assert metrics["accounting"]["decode_failures"] == 1
    assert metrics["accounting"]["valid_records"] == 1


# ---------------------------------------------------------------------------
# Errors, guards and report
# ---------------------------------------------------------------------------


def test_capacity_guard_raises(tmp_path: Path) -> None:
    path = write_lines(tmp_path, [record() for _ in range(5)])
    with pytest.raises(audit.CapacityError):
        run(path, capacity=2)


def test_total_count_mismatch_raises(tmp_path: Path) -> None:
    path = write_lines(tmp_path, [record(), record()])
    with pytest.raises(audit.TotalRecordCountError):
        audit.audit_event_file(path, expected_total_records=3, capacity=10)


def test_audit_rejects_non_positive_capacity(tmp_path: Path) -> None:
    path = write_lines(tmp_path, [record()])
    with pytest.raises(audit.AuditError):
        audit.audit_event_file(path, expected_total_records=1, capacity=0)


def test_report_is_json_safe_and_has_no_identifiers(tmp_path: Path) -> None:
    path = write_lines(tmp_path, [record(), record(user="user_000777")])
    result = run(path)
    report = audit.build_report(
        result, data_dir=tmp_path, event_path=path, git_revision="test"
    )
    text = json.dumps(report)
    assert "user_000777" not in text
    assert report["overall_status"] == "PASS"
    assert all(report["checks"].values())
    assert report["dataset"]["observed_total_records"] == 2


def test_exactness_classification_and_collision_metadata(tmp_path: Path) -> None:
    path = write_lines(tmp_path, [record(), record()])
    metrics = run(path).metrics
    exactness = metrics["measurement_exactness"]
    assert "accounting.*" in exactness["exact"]
    assert "matrix.density" in exactness["hash_based"]
    assert exactness["hash_space_bits"] == 64
    performance = metrics["performance"]
    assert performance["hash_collision_probability_bound"] >= (
        performance["hash_collision_probability_poisson_approximation"]
    )
    assert "uniform draws" in performance["hash_collision_assumptions"]
    assert metrics["duplicates"]["confirmation"]["confirmed_exact_duplicate_records"] == 1


def test_full_audit_confirms_duplicates_after_interleaved_records(tmp_path: Path) -> None:
    first = record()
    other = record(track_name="Song B", track_mbid=UUID_B)
    later_ts = "2009-04-08T01:57:48Z"
    ambiguous_a = record(timestamp=later_ts, track_mbid=UUID_B)
    ambiguous_b = record(timestamp=later_ts, track_mbid=UUID_C)
    path = write_lines(tmp_path, [first, other, first, first, ambiguous_a, ambiguous_b])
    confirmation = run(path).metrics["duplicates"]["confirmation"]

    assert confirmation["confirmed_exact_duplicate_records"] == 2
    assert confirmation["confirmed_repeated_user_item_timestamp_candidates"] == 3
    groups = {tuple(group["lines"]): group for group in confirmation["trip_groups"]}
    assert groups[(1, 3, 4)]["byte_identical"] is True
    assert groups[(5, 6)]["byte_identical"] is False
    assert groups[(5, 6)]["key_fields_identical"] is True
    assert groups[(5, 6)]["differing_fields"] == ["track_mbid"]


def test_report_output_path_guard(tmp_path: Path) -> None:
    data_dir = tmp_path / "raw"
    data_dir.mkdir()
    path = write_lines(data_dir, [record()], name=audit.EVENT_FILENAME)
    result = run(path)
    report = audit.build_report(
        result, data_dir=data_dir, event_path=path, git_revision="test"
    )
    with pytest.raises(ValueError):
        audit.write_audit_report(report, data_dir / "report.json", data_dir)
    with pytest.raises(ValueError):
        audit.write_audit_report(report, tmp_path / "report.txt", data_dir)
    written = audit.write_audit_report(
        report, tmp_path / "out" / "report.json", data_dir
    )
    assert written.is_file()
    assert json.loads(written.read_text(encoding="utf-8"))["overall_status"] == "PASS"


def test_two_runs_are_deterministic(tmp_path: Path) -> None:
    lines = [
        record(user="user_000001", timestamp="2009-05-04T23:08:57Z"),
        record(user="user_000001", timestamp="2009-05-06T00:00:00Z"),
        record(user="user_000002", timestamp="2009-06-19T18:06:06Z", track_mbid=""),
    ]
    path = write_lines(tmp_path, lines)
    first = run(path)
    second = run(path)
    keys = (
        "accounting",
        "missing_values",
        "mbid_validation",
        "timestamps",
        "encoding",
        "duplicates",
        "catalog",
        "identity_consistency",
        "matrix",
    )
    for key in keys:
        assert json.dumps(first.metrics[key], sort_keys=True) == json.dumps(
            second.metrics[key], sort_keys=True
        )


def test_source_size_metadata_recorded(tmp_path: Path) -> None:
    path = write_lines(tmp_path, [record(), record()])
    result = run(path)
    assert result.source_size_before == path.stat().st_size
    assert result.source_size_after == path.stat().st_size
    assert result.source_unchanged is True
