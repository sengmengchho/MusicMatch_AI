"""Deterministic unit tests for the Step 2.4 exploration helpers.

All fixtures are small synthetic files. The real 2.36 GiB dataset is never
opened by these tests.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from ml.data_collection import explore_dataset as explore

VALID_TIMESTAMP = "2009-04-08T01:57:47Z"


def event_bytes(
    user: str = "user_000001",
    timestamp: str = VALID_TIMESTAMP,
    artist_mbid: str = "artist-mbid",
    artist_name: str = "Artist",
    track_mbid: str = "track-mbid",
    track_name: str = "Song",
    ending: bytes = b"\n",
) -> bytes:
    fields = (user, timestamp, artist_mbid, artist_name, track_mbid, track_name)
    return "\t".join(fields).encode("utf-8") + ending


def write_events(path: Path, lines: list[bytes]) -> None:
    path.write_bytes(b"".join(lines))


def sample_file(
    path: Path,
    lines: list[bytes],
    sample_size: int | None = None,
    expected_total: int | None = None,
) -> explore.SampleResult:
    total = len(lines)
    plan = explore.make_sampling_plan(total, sample_size or total, seed=explore.RANDOM_SEED)
    return explore.stream_sample(
        path,
        plan,
        total if expected_total is None else expected_total,
    )


def dataframe(rows: list[dict[str, str]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows, columns=list(explore.EVENT_COLUMNS))
    for column in frame.columns:
        frame[column] = frame[column].astype("string")
    return frame


def test_sampling_plan_identical_for_same_seed() -> None:
    first = explore.make_sampling_plan(1_000, 50, seed=42)
    second = explore.make_sampling_plan(1_000, 50, seed=42)
    assert first == second


def test_sampling_plan_without_replacement() -> None:
    plan = explore.make_sampling_plan(1_000, 120, seed=7)
    assert len(plan) == len(set(plan))


def test_sampling_plan_respects_requested_size() -> None:
    plan = explore.make_sampling_plan(500, 37, seed=1)
    assert len(plan) == 37
    assert plan == tuple(sorted(plan))


def test_sampling_plan_rejects_size_larger_than_population() -> None:
    with pytest.raises(explore.SampleSizeError):
        explore.make_sampling_plan(10, 11, seed=1)


@pytest.mark.parametrize("sample_size", [0, -1])
def test_sampling_plan_rejects_invalid_size(sample_size: int) -> None:
    with pytest.raises(explore.SampleSizeError):
        explore.make_sampling_plan(10, sample_size, seed=1)


def test_sampling_positions_stay_within_bounds() -> None:
    total = 250
    plan = explore.make_sampling_plan(total, 30, seed=3)
    assert all(0 <= position < total for position in plan)


def test_stream_sample_records_strict_decode_failures(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    lines = [
        event_bytes(user="u1"),
        event_bytes(user="u2"),
        b"u3\t" + VALID_TIMESTAMP.encode() + b"\t\xff\xfe\tBroken\t\tSong\n",
        event_bytes(user="u4"),
    ]
    write_events(path, lines)
    result = sample_file(path, lines)
    assert len(result.decode_failures) == 1
    assert result.decode_failures[0]["position"] == 2
    assert len(result.records) == 3
    summary = explore.sample_summary(result)
    assert summary["excluded_records"] == 1
    assert summary["accounting_invariant"] is True


def test_empty_mbids_are_preserved_not_converted_to_null(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    lines = [event_bytes(artist_mbid="", track_mbid="")]
    write_events(path, lines)
    result = sample_file(path, lines)
    frame = explore.build_sample_dataframe(result.records)
    assert frame.loc[0, "artist_mbid"] == ""
    assert not pd.isna(frame.loc[0, "artist_mbid"])
    assert frame.loc[0, "track_mbid"] == ""
    assert not pd.isna(frame.loc[0, "track_mbid"])


def test_stream_sample_reports_malformed_selected_records(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    lines = [
        b"u1\t" + VALID_TIMESTAMP.encode() + b"\tam\tArtist\ttm\n",
        event_bytes(user="u2"),
    ]
    write_events(path, lines)
    result = sample_file(path, lines)
    assert len(result.malformed_records) == 1
    assert result.malformed_records[0]["field_count"] == 5
    assert len(result.records) == 1


def test_stream_sample_detects_unexpected_total_record_count(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    lines = [event_bytes(user="u1"), event_bytes(user="u2")]
    write_events(path, lines)
    plan = explore.make_sampling_plan(2, 2, seed=1)
    with pytest.raises(explore.TotalRecordCountError):
        explore.stream_sample(path, plan, expected_total_records=3)


def test_missing_value_rates_are_calculated_correctly() -> None:
    frame = pd.DataFrame(
        {
            "artist_mbid": ["", "x", None, "   "],
            "track_mbid": ["y", "y", "y", "y"],
        }
    ).astype("string")
    table = {row["column"]: row for row in explore.missing_value_table(frame)}
    artist = table["artist_mbid"]
    assert artist["analyzed_records"] == 4
    assert artist["null_count"] == 1
    assert artist["blank_count"] == 2
    assert artist["missing_count"] == 3
    assert artist["nonmissing_count"] == 1
    assert artist["missing_rate_percent"] == pytest.approx(75.0)
    assert table["track_mbid"]["missing_count"] == 0


def test_provisional_identity_distinguishes_same_title_by_different_artists() -> None:
    first = explore.provisional_item_key("Artist One", "Shared Title")
    second = explore.provisional_item_key("Artist Two", "Shared Title")
    assert first is not None and second is not None
    assert first != second

    frame = dataframe(
        [
            {"artist_name": "Artist One", "track_name": "Shared Title"},
            {"artist_name": "Artist Two", "track_name": "Shared Title"},
        ]
    )
    eligible, excluded = explore.make_provisional_items(frame)
    assert excluded == 0
    assert eligible["item_key"].nunique() == 2


def test_missing_identity_fields_are_excluded() -> None:
    frame = dataframe(
        [
            {"artist_name": "Artist", "track_name": "Song"},
            {"artist_name": "", "track_name": "Song"},
            {"artist_name": "Artist", "track_name": None},
        ]
    )
    eligible, excluded = explore.make_provisional_items(frame)
    assert excluded == 2
    assert len(eligible) == 1
    assert explore.provisional_item_key(None, "Song") is None
    assert explore.provisional_item_key("", "Song") is None


def test_repeated_user_item_events_count_as_one_distinct_pair() -> None:
    frame = dataframe(
        [
            {"user_id": "u1", "artist_name": "Artist", "track_name": "Song"},
            {"user_id": "u1", "artist_name": "Artist", "track_name": "Song"},
        ]
    )
    eligible, _ = explore.make_provisional_items(frame)
    stats = explore.matrix_stats(eligible)
    assert stats["eligible_interaction_events"] == 2
    assert stats["distinct_observed_pairs"] == 1
    assert stats["density"] == pytest.approx(1.0)
    assert stats["sparsity"] == pytest.approx(0.0)


def test_density_and_sparsity_are_correct() -> None:
    frame = dataframe(
        [
            {"user_id": "u1", "artist_name": "A", "track_name": "x"},
            {"user_id": "u1", "artist_name": "A", "track_name": "y"},
            {"user_id": "u2", "artist_name": "A", "track_name": "x"},
        ]
    )
    eligible, _ = explore.make_provisional_items(frame)
    stats = explore.matrix_stats(eligible)
    assert stats["eligible_users"] == 2
    assert stats["eligible_items"] == 2
    assert stats["possible_pairs"] == 4
    assert stats["distinct_observed_pairs"] == 3
    assert stats["density"] == pytest.approx(0.75)
    assert stats["sparsity"] == pytest.approx(0.25)
    assert stats["density"] + stats["sparsity"] == pytest.approx(1.0)


def test_zero_dimension_matrix_is_handled_safely() -> None:
    frame = pd.DataFrame(columns=["user_id", "item_key"]).astype("string")
    stats = explore.matrix_stats(frame)
    assert stats["eligible_users"] == 0
    assert stats["eligible_items"] == 0
    assert stats["possible_pairs"] == 0
    assert stats["density"] is None
    assert stats["sparsity"] is None


def test_cumulative_item_coverage_is_correct() -> None:
    frequencies = pd.Series([4, 3, 2, 1])
    result = explore.cumulative_coverage(frequencies, fractions=(0.5, 1.0))
    points = {point["fraction"]: point for point in result["points"]}
    assert result["items"] == 4
    assert result["total_events"] == 10
    assert points[0.5]["k"] == 2
    assert points[0.5]["coverage_percent"] == pytest.approx(70.0)
    assert points[1.0]["coverage_percent"] == pytest.approx(100.0)

    curve = explore.coverage_curve(frequencies)
    assert curve["cumulative_percent"] == sorted(curve["cumulative_percent"])


def test_utc_timestamp_parsing_handles_invalid_values() -> None:
    parsed, failures = explore.parse_utc_timestamps(
        pd.Series([VALID_TIMESTAMP, "not-a-timestamp", ""], dtype="string")
    )
    assert failures == 2
    assert parsed.dt.tz is not None
    assert str(parsed.dt.tz) == "UTC"
    assert parsed.iloc[0].year == 2009


def test_json_report_serialization_uses_finite_values(tmp_path: Path) -> None:
    data_dir = tmp_path / "data" / "raw" / "lastfm-dataset-1K"
    data_dir.mkdir(parents=True)
    output = tmp_path / "artifacts" / "metrics" / "dataset_exploration.json"
    report = {
        "count": 3,
        "numpy_int": pd.Series([1]).iloc[0],
        "infinite": float("nan"),
        "null": pd.NA,
        "nested": [{"rate": 12.5}, None],
    }
    written = explore.write_exploration_report(report, output, data_dir)
    loaded = json.loads(written.read_text(encoding="utf-8"))
    assert loaded["count"] == 3
    assert loaded["infinite"] is None
    assert loaded["null"] is None
    assert loaded["nested"][0]["rate"] == 12.5


def test_generated_output_cannot_overwrite_raw_dataset(tmp_path: Path) -> None:
    data_dir = tmp_path / "data" / "raw" / "lastfm-dataset-1K"
    data_dir.mkdir(parents=True)
    with pytest.raises(ValueError):
        explore.write_exploration_report({}, data_dir / "report.json", data_dir)
    with pytest.raises(ValueError):
        explore.validate_figure_path(data_dir / "figure.png", data_dir)
    with pytest.raises(ValueError):
        explore.validate_figure_path(tmp_path / "events.tsv", data_dir)


def test_sample_fingerprint_is_deterministic_across_runs(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    lines = [event_bytes(user=f"u{index}") for index in range(20)]
    write_events(path, lines)
    first = sample_file(path, lines, sample_size=10)
    second = sample_file(path, lines, sample_size=10)
    assert first.fingerprint == second.fingerprint
    assert first.selected_positions == second.selected_positions


def test_sample_accounting_with_excluded_records(tmp_path: Path) -> None:
    path = tmp_path / "events.tsv"
    lines = [
        event_bytes(user="u1"),
        b"u2\t" + VALID_TIMESTAMP.encode() + b"\tam\tArtist\ttm\n",
        event_bytes(user="u3"),
    ]
    write_events(path, lines)
    result = sample_file(path, lines)
    summary = explore.sample_summary(result)
    assert summary["selected_records"] == 3
    assert summary["analyzable_records"] == 2
    assert summary["excluded_records"] == 1
    assert summary["accounting_invariant"] is True
    assert summary["source_unchanged"] is True
