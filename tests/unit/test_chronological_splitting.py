"""Step 3.4 chronology tests use small fictional identity tables."""

import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from ml.preprocessing.cleaning import file_hash
from ml.preprocessing.config import load_config
from ml.preprocessing.schemas import IDENTITY
from ml.preprocessing.splitting import (
    ROOT,
    boundary_plan,
    partition,
    publish_run,
    training_catalog,
)

BASE = 1230768000  # 2009-01-01T00:00:00Z


def make_identity(tmp_path: Path, rows: list[tuple[int, str, str]]) -> Path:
    """Build an identity-schema table from (epoch, user, recording) triples."""
    tmp_path.mkdir(parents=True, exist_ok=True)
    timestamps = [datetime.fromtimestamp(epoch, UTC) for epoch, _, _ in rows]
    table = pa.Table.from_arrays(
        [
            pa.array([user for _, user, _ in rows], type=pa.string()),
            pa.array(
                [value.strftime("%Y-%m-%dT%H:%M:%SZ") for value in timestamps],
                type=pa.string(),
            ),
            pa.repeat(pa.scalar("artist"), len(rows)),
            pa.repeat(pa.scalar("Artist"), len(rows)),
            pa.repeat(pa.scalar("track"), len(rows)),
            pa.array([key for _, _, key in rows], type=pa.string()),
            pa.repeat(pa.scalar("a" * 64), len(rows)),
            pa.array(range(1, len(rows) + 1), type=pa.int64()),
            pa.repeat(pa.scalar("phase2-approved-v1"), len(rows)),
            pa.array(
                [["identity_pair_multiple_recording_mbids"]] * len(rows),
                type=pa.list_(pa.string()),
            ),
            pa.array(timestamps, type=pa.timestamp("s", tz="UTC")),
            pa.repeat(pa.scalar("recording_mbid"), len(rows)),
            pa.array([f"recording_mbid:v1:{key}" for _, _, key in rows], type=pa.string()),
            pa.repeat(pa.scalar("artist_name:v1:artist"), len(rows)),
            pa.repeat(pa.scalar("track_name:v1:track"), len(rows)),
        ],
        schema=IDENTITY,
    )
    path = tmp_path / "identity.parquet"
    pq.write_table(table, path, compression="zstd", write_page_checksum=True)
    return path


def config_for(tmp_path: Path, chunk_rows: int = 3):
    config = replace(load_config(ROOT / "configs/preprocessing.yaml", ROOT), root=tmp_path)
    config.settings["resources"]["chunk_rows"] = chunk_rows
    return config


def run_partition(tmp_path: Path, rows, chunk_rows: int = 3, name: str = "run"):
    directory = tmp_path / name
    config = config_for(directory, chunk_rows)
    source = make_identity(directory, rows)
    plan = boundary_plan(source, config, len(rows), batch_rows=chunk_rows)
    catalog = training_catalog(source, config, plan, len(rows))
    outputs = {split: directory / f"{split}.parquet" for split in ("train", "validation", "test")}
    result = partition(source, outputs, config, plan, catalog, len(rows))
    return config, source, outputs, plan, catalog, result


def simple_rows():
    rows = []
    for index in range(3):
        rows.append((BASE, f"u{index % 2 + 1}", f"K{index % 3}"))
    for index in range(5):
        rows.append((BASE + 1, f"u{index % 2 + 1}", f"K{index % 3}"))
    rows.append((BASE + 2, "u1", "K1"))
    rows.append((BASE + 3, "u2", "K2"))
    return rows


def cold_rows():
    rows = []
    for second in (0, 1):
        for index in range(16):
            rows.append((BASE + second, f"u{index % 2 + 1}", f"K{index % 2 + 1}"))
    rows.extend(
        [
            (BASE + 2, "u1", "K1"),
            (BASE + 2, "u9", "K2"),
            (BASE + 2, "u2", "K3"),
            (BASE + 2, "u9", "K4"),
            (BASE + 3, "u2", "K1"),
            (BASE + 3, "u10", "K2"),
            (BASE + 3, "u1", "K5"),
            (BASE + 3, "u10", "K6"),
        ]
    )
    return rows


def read_rows(path: Path) -> list[dict]:
    return pq.read_table(path).cast(IDENTITY).to_pylist()


def test_boundaries_keep_identical_timestamps_together(tmp_path):
    _, _, outputs, plan, _, result = run_partition(tmp_path, simple_rows(), chunk_rows=2)
    assert plan["counts"] == {"train": 8, "validation": 1, "test": 1}
    assert plan["proportions"] == {"train": 0.8, "validation": 0.1, "test": 0.1}
    assert plan["train_end_utc"] == "2009-01-01T00:00:01Z"
    assert plan["validation_end_utc"] == "2009-01-01T00:00:02Z"
    assert plan["events_at_train_boundary"] == 5
    assert result["splits"]["train"]["max_utc"] == plan["train_end_utc"]
    assert result["splits"]["validation"]["max_utc"] == plan["validation_end_utc"]
    assert result["splits"]["train"]["max_epoch"] < result["splits"]["validation"]["min_epoch"]
    assert result["splits"]["validation"]["max_epoch"] < result["splits"]["test"]["min_epoch"]
    assert [len(read_rows(outputs[name])) for name in ("train", "validation", "test")] == [8, 1, 1]


def test_exact_boundary_and_nonempty_partition_checks(tmp_path):
    exact = [(BASE, f"u{index % 2 + 1}", f"K{index % 2 + 1}") for index in range(8)]
    exact.extend([(BASE + 1, "u1", "K1"), (BASE + 2, "u1", "K1")])
    _, _, _, plan, _, _ = run_partition(tmp_path / "exact", exact, chunk_rows=1)
    assert plan["counts"] == {"train": 8, "validation": 1, "test": 1}
    assert plan["train_end_utc"] == "2009-01-01T00:00:00Z"
    assert plan["validation_end_utc"] == "2009-01-01T00:00:01Z"

    impossible = [(BASE, f"u{index}", f"K{index}") for index in range(7)]
    impossible.extend([(BASE + 1, f"u{index}", f"K{index}") for index in range(4)])
    impossible.append((BASE + 2, "u0", "K0"))
    directory = tmp_path / "impossible"
    source = make_identity(directory, impossible)
    with pytest.raises(ValueError, match="three nonempty"):
        boundary_plan(source, config_for(directory), len(impossible))


def test_unsorted_timestamp_input_partitions_by_timestamp_not_row_order(tmp_path):
    rows = simple_rows()
    _, _, sorted_outputs, sorted_plan, _, sorted_result = run_partition(
        tmp_path / "sorted", rows, chunk_rows=3
    )
    shuffled = list(reversed(rows))
    _, _, shuffled_outputs, shuffled_plan, _, shuffled_result = run_partition(
        tmp_path / "shuffled", shuffled, chunk_rows=2
    )
    assert shuffled_plan["counts"] == sorted_plan["counts"]
    assert shuffled_plan["train_end_utc"] == sorted_plan["train_end_utc"]
    assert shuffled_plan["validation_end_utc"] == sorted_plan["validation_end_utc"]
    for name in ("train", "validation", "test"):
        lines = [row["source_line"] for row in read_rows(shuffled_outputs[name])]
        assert lines == sorted(lines)
        assert shuffled_result["splits"][name]["rows"] == sorted_result["splits"][name]["rows"]


def test_cold_start_categories_and_training_catalog_are_exact(tmp_path):
    _, _, _, plan, catalog, result = run_partition(tmp_path, cold_rows(), chunk_rows=5)
    assert plan["counts"] == {"train": 32, "validation": 4, "test": 4}
    assert catalog["users"] == {"u1", "u2"}
    assert catalog["items"] == {"recording_mbid:v1:K1", "recording_mbid:v1:K2"}
    validation = result["splits"]["validation"]
    test = result["splits"]["test"]
    assert validation["cold_start_events"] == {
        "warm": 1,
        "cold_user": 1,
        "cold_item": 1,
        "both_cold": 1,
    }
    assert test["cold_start_events"] == {
        "warm": 1,
        "cold_user": 1,
        "cold_item": 1,
        "both_cold": 1,
    }
    assert validation["unseen_users"] == 1
    assert validation["unseen_items"] == 2
    assert validation["candidate_eligible_events"] == 2
    assert validation["unreachable_events"] == 2
    assert result["accounting"]["catalog_training_rows"] == 32
    assert result["accounting"]["split_row_sum"] == 40
    assert result["overlap"]["users"]["train_validation"] == 2


def test_future_rows_cannot_change_training_eligibility(tmp_path):
    base = cold_rows()
    changed = list(base)
    for index in range(32, 40):
        epoch, _, _ = base[index]
        changed[index] = (epoch, "future-user", f"future-item-{index}")
    _, _, _, base_plan, base_catalog, base_result = run_partition(
        tmp_path / "base", base, chunk_rows=7
    )
    _, _, _, changed_plan, changed_catalog, changed_result = run_partition(
        tmp_path / "changed", changed, chunk_rows=4
    )
    assert base_plan["counts"] == changed_plan["counts"]
    assert base_plan["train_end_utc"] == changed_plan["train_end_utc"]
    assert base_catalog["users"] == changed_catalog["users"]
    assert base_catalog["items"] == changed_catalog["items"]
    assert base_result["digests"]["train"] == changed_result["digests"]["train"]
    assert base_result["digests"]["validation"] != changed_result["digests"]["validation"]


def test_chunk_size_does_not_change_boundaries_or_outputs(tmp_path):
    _, _, first_outputs, first_plan, _, first = run_partition(
        tmp_path / "one", cold_rows(), chunk_rows=1
    )
    _, _, second_outputs, second_plan, _, second = run_partition(
        tmp_path / "many", cold_rows(), chunk_rows=100
    )
    for key in (
        "counts",
        "proportions",
        "train_end_utc",
        "validation_end_utc",
        "events_at_train_boundary",
        "events_at_validation_boundary",
    ):
        assert first_plan[key] == second_plan[key]
    assert first["digests"] == second["digests"]
    assert first["splits"] == second["splits"]
    assert first["overlap"] == second["overlap"]
    for name in ("train", "validation", "test"):
        assert read_rows(first_outputs[name]) == read_rows(second_outputs[name])


def test_provenance_schema_and_source_line_coverage(tmp_path):
    _, source, outputs, plan, _, result = run_partition(tmp_path, simple_rows(), chunk_rows=2)
    before = {row["source_line"]: row for row in read_rows(source)}
    seen = []
    for name in ("train", "validation", "test"):
        reader = pq.ParquetFile(outputs[name], page_checksum_verification=True)
        assert reader.schema_arrow.names == IDENTITY.names
        for row in read_rows(outputs[name]):
            original = before[row["source_line"]]
            assert row == original
            seen.append(row["source_line"])
    assert sorted(seen) == sorted(before)
    assert len(seen) == len(set(seen)) == 10
    assert result["accounting"]["split_row_sum"] == 10
    assert (
        result["accounting"]["source_line_coverage_sha256"]
        == hashlib.sha256(np.array(sorted(seen), dtype=np.int64).tobytes()).hexdigest()
    )
    assert plan["counts"]["train"] + plan["counts"]["validation"] + plan["counts"]["test"] == 10


def test_publication_switches_manifest_last_and_preserves_previous_generation(tmp_path):
    rows = simple_rows()
    config = config_for(tmp_path)
    source = make_identity(tmp_path, rows)
    digest = file_hash(source)
    metadata = {"step": "3.3", "created_utc": "2026-12-02T00:00:00+00:00"}
    first = publish_run(config, source, len(rows), digest, metadata)
    manifest = tmp_path / "artifacts/metrics/chronological_splitting.json"
    original = manifest.read_bytes()
    files = set(tmp_path.glob("data/processed/splits/*.parquet"))
    assert len(files) == 3
    assert "boundaries" in json.loads(original)
    assert "_source_lines" not in json.loads(original)["boundaries"]
    assert set(json.loads(original)["outputs"]) == {"train", "validation", "test"}
    assert first["accounting"]["source_rows"] == len(rows)

    with pytest.raises(ValueError, match="changed during chronological"):
        publish_run(config, source, len(rows), "0" * 64, metadata)
    assert manifest.read_bytes() == original
    assert set(tmp_path.glob("data/processed/splits/*.parquet")) == files
    assert not list(tmp_path.glob("data/processed/splits/.*.tmp"))
