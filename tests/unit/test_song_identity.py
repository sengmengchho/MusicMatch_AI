"""Step 3.3 identity cases use only small fictional event tables."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from ml.preprocessing.cleaning import file_hash
from ml.preprocessing.config import load_config
from ml.preprocessing.identity import (
    FALLBACK_PREFIX,
    MBID_PREFIX,
    ROOT,
    analyze,
    fallback_key,
    identity_parts,
    partition,
    publish_run,
)
from ml.preprocessing.schemas import CLEANED, IDENTITY

A = "11111111-1111-4111-8111-111111111111"
B = "22222222-2222-4222-8222-222222222222"
ROWS = [
    (A, "Paper Quartet", A, "Fold", []),
    (A, "Paper Quartet", A.upper(), "Fold", []),
    (B, "Paper Quartet", B, "Fold", []),
    (A, "Paper Quartet", A, "Lantern", []),
    ("", "Paper Quartet", "", "Fold", ["missing_track_mbid", "missing_artist_mbid"]),
    ("", "Solo", "", "Only", []),
    ("", "Bad", "not-a-uuid", "Id", []),
    ("", "   ", "", "No Artist", []),
    ("", "Café", "", "Déjà", []),
    ("", "Cafe\u0301", "", "De\u0301ja\u0300", []),
    ("", "A", "", "B:C", []),
    ("", "A:B", "", "C", []),
]


def make_input(tmp_path: Path) -> Path:
    start = datetime(2008, 1, 1, tzinfo=UTC)
    timestamps = [start + timedelta(seconds=i) for i in range(len(ROWS))]
    table = pa.Table.from_arrays(
        [
            pa.array(["demo"] * len(ROWS), type=pa.string()),
            pa.array(
                [value.strftime("%Y-%m-%dT%H:%M:%SZ") for value in timestamps],
                type=pa.string(),
            ),
            pa.array([row[0] for row in ROWS], type=pa.string()),
            pa.array([row[1] for row in ROWS], type=pa.string()),
            pa.array([row[2] for row in ROWS], type=pa.string()),
            pa.array([row[3] for row in ROWS], type=pa.string()),
            pa.repeat(pa.scalar("a" * 64), len(ROWS)),
            pa.array(range(1, len(ROWS) + 1), type=pa.int64()),
            pa.repeat(pa.scalar("phase2-approved-v1"), len(ROWS)),
            pa.array([row[4] for row in ROWS], type=pa.list_(pa.string())),
            pa.array(timestamps, type=pa.timestamp("s", tz="UTC")),
        ],
        schema=CLEANED,
    )
    path = tmp_path / "cleaned.parquet"
    pq.write_table(table, path, compression="zstd", write_page_checksum=True)
    return path


def run_fixture(tmp_path: Path, chunk_rows: int = 4):
    tmp_path.mkdir(parents=True, exist_ok=True)
    config = replace(load_config(ROOT / "configs/preprocessing.yaml", ROOT), root=tmp_path)
    config.settings["resources"]["chunk_rows"] = chunk_rows
    source = make_input(tmp_path)
    output = tmp_path / "identity.parquet"
    result = partition(source, output, config, len(ROWS))
    return config, source, output, result


def rows_by_line(path: Path) -> dict[int, dict]:
    table = pq.read_table(path).cast(IDENTITY)
    return {row["source_line"]: row for row in table.to_pylist()}


def test_mbid_namespace_is_canonical_and_distinct_from_fallback(tmp_path):
    _, _, output, result = run_fixture(tmp_path)
    rows = rows_by_line(output)
    assert rows[1]["identity_namespace"] == "recording_mbid"
    assert rows[1]["recording_key"] == f"{MBID_PREFIX}{A}"
    assert rows[2]["recording_key"] == rows[1]["recording_key"]
    assert rows[3]["recording_key"] == f"{MBID_PREFIX}{B}"
    assert rows[1]["recording_key"] != rows[3]["recording_key"]
    assert rows[5]["identity_namespace"] == "artist_track_tuple"
    assert rows[5]["recording_key"].startswith(FALLBACK_PREFIX)
    assert rows[5]["recording_key"] != rows[1]["recording_key"]
    assert result["catalog_before"]["normalized_artist_track_pairs"] == 7
    assert result["catalog_after"]["recording_mbid_namespace_keys"] == 2
    assert result["catalog_after"]["artist_track_tuple_namespace_keys"] == 6
    assert result["catalog_after"]["namespace_separated_identity_keys"] == 8


def test_ambiguities_are_flagged_without_merging(tmp_path):
    _, _, output, result = run_fixture(tmp_path)
    rows = rows_by_line(output)
    for line in (1, 2, 3, 5):
        assert "identity_pair_multiple_recording_mbids" in rows[line]["quality_flags"]
    for line in (1, 2, 4):
        assert "identity_mbid_multiple_artist_title" in rows[line]["quality_flags"]
    assert "identity_fallback_pair_seen_with_mbid" in rows[5]["quality_flags"]
    assert "identity_invalid_recording_mbid" in rows[7]["quality_flags"]
    assert "identity_unusable_fallback_name" in rows[8]["quality_flags"]
    assert rows[8]["recording_key"] is None

    ambiguity = result["ambiguity"]
    assert ambiguity["artist_title_pairs_with_multiple_recording_mbids"] == 1
    assert ambiguity["recording_mbids_with_multiple_artist_title_pairs"] == 1
    assert ambiguity["fallback_pairs_seen_with_any_recording_mbid"] == 1
    assert ambiguity["identity_flags"] == {
        "identity_invalid_recording_mbid": 1,
        "identity_unusable_fallback_name": 1,
        "identity_mbid_multiple_artist_title": 3,
        "identity_pair_multiple_recording_mbids": 4,
        "identity_fallback_pair_seen_with_mbid": 1,
    }
    assert ambiguity["events_requiring_identity_review"] == 7


def test_provenance_and_existing_flags_are_preserved(tmp_path):
    _, source, output, result = run_fixture(tmp_path)
    before = pq.read_table(source).to_pylist()
    after = rows_by_line(output)
    for original in before:
        row = after[original["source_line"]]
        for name in (
            "user_id",
            "timestamp",
            "artist_mbid",
            "artist_name",
            "track_mbid",
            "track_name",
            "source_sha256",
            "source_line",
            "policy_version",
            "timestamp_utc",
        ):
            assert row[name] == original[name]
        assert row["quality_flags"][: len(original["quality_flags"])] == original[
            "quality_flags"
        ]
    assert result["accounting"]["source_rows"] == result["accounting"]["output_rows"]
    assert result["events"]["without_identity_key"] == 1


def test_normalization_and_component_boundaries_prevent_collisions(tmp_path):
    _, _, output, _ = run_fixture(tmp_path)
    rows = rows_by_line(output)
    assert rows[9]["recording_key"] == rows[10]["recording_key"]
    assert rows[11]["recording_key"] != rows[12]["recording_key"]
    assert fallback_key("A", "B:C") != fallback_key("A:B", "C")
    assert (
        identity_parts("", "Café", "", "Déjà")[1]
        == identity_parts("", "Cafe\u0301", "", "De\u0301ja\u0300")[1]
    )
    assert identity_parts("", "Café", "", "Déjà")[6] is None


def test_identity_keys_are_chunk_independent(tmp_path):
    first_config, _, first_output, first = run_fixture(tmp_path / "one", 1)
    second_config, _, second_output, second = run_fixture(tmp_path / "seven", 7)
    assert first_config.settings["resources"]["chunk_rows"] == 1
    assert second_config.settings["resources"]["chunk_rows"] == 7
    first_rows = pq.read_table(first_output).to_pylist()
    second_rows = pq.read_table(second_output).to_pylist()
    key_fields = ("source_line", "identity_namespace", "recording_key", "artist_key", "title_key")
    assert [[row[name] for name in key_fields] for row in first_rows] == [
        [row[name] for name in key_fields] for row in second_rows
    ]
    assert first["digests"] == second["digests"]
    assert first["catalog_before"] == second["catalog_before"]
    assert first["catalog_after"] == second["catalog_after"]


def test_analysis_counts_are_exact_and_output_contract_matches(tmp_path):
    config, source, output, result = run_fixture(tmp_path)
    analysis = analyze(source, config)
    assert analysis["events"] == len(ROWS)
    assert analysis["artist_names"] == {
        "Paper Quartet",
        "Solo",
        "Bad",
        "Café",
        "A",
        "A:B",
    }
    assert len(analysis["pairs_all"]) == 7
    assert pq.ParquetFile(output).schema_arrow.names == IDENTITY.names
    assert pq.read_table(output).cast(IDENTITY).schema == IDENTITY
    assert result["measurement_exactness"]["identity_key_collision_upper_bound"] >= 0
    assert result["digests"]["cleaned_source_columns"]


def test_publication_switches_manifest_last_and_keeps_previous_generation(tmp_path):
    config, source, _, _ = run_fixture(tmp_path)
    digest = file_hash(source)
    metadata = {"step": "3.2", "created_utc": "2026-12-02T00:00:00+00:00"}
    first = publish_run(config, source, len(ROWS), digest, metadata)
    manifest = tmp_path / "artifacts/metrics/song_identity.json"
    original = manifest.read_bytes()
    files = set(tmp_path.glob("data/interim/identity_resolved/*.parquet"))
    assert len(files) == 1
    assert json.loads(original)["implementation_sha256"] == first["implementation_sha256"]

    with pytest.raises(ValueError, match="changed during identity"):
        publish_run(config, source, len(ROWS), "0" * 64, metadata)
    assert manifest.read_bytes() == original
    assert set(tmp_path.glob("data/interim/identity_resolved/*.parquet")) == files
    assert set(json.loads(original)["output"]) == {"path", "bytes", "file_sha256"}
