"""Step 3.2 regression cases use only the checked-in fictional events."""

import json
from dataclasses import replace

import pyarrow.parquet as pq
import pytest

from ml.preprocessing.cleaning import (
    CATEGORIES,
    ROOT,
    file_hash,
    load_config,
    partition,
    publish_run,
    validate_run,
)


def fixture_run(tmp_path, chunk):
    cfg = load_config(ROOT / "configs/preprocessing.yaml", ROOT)
    cfg.settings["resources"]["chunk_rows"] = chunk
    directory = tmp_path / str(chunk)
    directory.mkdir()
    paths = {k: directory / (k + ".parquet") for k in CATEGORIES}
    result = partition(cfg.fixture, paths, cfg, file_hash(cfg.fixture), {2: 1})
    return result, {k: pq.read_table(p).to_pylist() for k, p in paths.items()}


def test_byte_copy_and_ambiguous_repeats_across_chunks(tmp_path):
    result, rows = fixture_run(tmp_path, 1)
    validate_run(result, dict(cleaned=10, redundant=1, quarantine=2))
    retained = {r["source_line"]: r for r in rows["cleaned"]}
    (excluded,) = rows["redundant"]
    assert (excluded["source_line"], excluded["survivor_line"]) == (2, 1)
    assert excluded["reason"] == "byte_identical_copy"
    assert retained[1]["timestamp"] == retained[3]["timestamp"]
    assert retained[1]["track_mbid"] != retained[3]["track_mbid"]
    assert retained[1]["track_mbid"] == retained[4]["track_mbid"]
    assert retained[1]["timestamp"] != retained[4]["timestamp"]
    assert "track_name_pair_multiple_ids" in retained[1]["quality_flags"]


def test_names_identifiers_dates_and_lineage(tmp_path):
    result, rows = fixture_run(tmp_path, 3)
    kept = {r["source_line"]: r for r in rows["cleaned"]}
    assert set(kept[5]["quality_flags"]) >= {"missing_track_mbid", "missing_artist_mbid"}
    assert kept[5]["artist_mbid"] == kept[5]["track_mbid"] == ""
    assert "possible_mojibake" in kept[6]["quality_flags"] and "Ã" in kept[6]["artist_name"]
    assert "control_character" in kept[7]["quality_flags"] and "\x01" in kept[7]["track_name"]
    assert result["text_repairs"] == 0
    assert len({r["source_sha256"] for records in rows.values() for r in records}) == 1
    assert sorted(r["source_line"] for v in rows.values() for r in v) == list(range(1, 14))
    assert [r["timestamp"][:4] for r in rows["quarantine"]] == ["2010", "2013"]
    assert all(r["reason"] == "isolated_late_timestamp" for r in rows["quarantine"])


def test_chunk_independent_logical_fingerprints(tmp_path):
    first, rows = fixture_run(tmp_path, 1)
    second, other = fixture_run(tmp_path, 7)
    assert rows == other
    assert first["categories"] == second["categories"]
    for k in CATEGORIES:
        assert first["outputs"][k]["logical_sha256"] == second["outputs"][k]["logical_sha256"]


def test_failed_publication_leaves_previous_generation(tmp_path):
    cfg = replace(load_config(ROOT / "configs/preprocessing.yaml", ROOT), root=tmp_path)
    digest = file_hash(cfg.fixture)
    expected = dict(cleaned=10, redundant=1, quarantine=2)
    publish_run(cfg, cfg.fixture, digest, {2: 1}, expected, {}, False)
    manifest = tmp_path / "artifacts/metrics/data_cleaning.json"
    original = manifest.read_bytes()
    files = set(tmp_path.glob("data/interim/*/*.parquet"))
    for pairs, error in [({3: 1}, "byte comparison"), ({}, "dispositions")]:
        with pytest.raises(ValueError, match=error):
            publish_run(cfg, cfg.fixture, digest, pairs, expected, {}, False)
    assert manifest.read_bytes() == original
    assert set(tmp_path.glob("data/interim/*/*.parquet")) == files
    for entry in json.loads(original)["outputs"].values():
        assert file_hash(tmp_path / entry["path"]) == entry["file_sha256"]


def test_late_continuous_activity_is_retained(tmp_path):
    cfg = load_config(ROOT / "configs/preprocessing.yaml", ROOT)
    fixture = tmp_path / "dates.tsv"
    fixture.write_bytes(
        b"demo\t2009-05-06T00:00:00Z\t\tname\t\ttitle\n"
        b"demo\t2009-06-19T23:59:59Z\t\tname\t\ttitle\n"
    )
    paths = {k: tmp_path / (k + ".parquet") for k in CATEGORIES}
    r = partition(fixture, paths, cfg, file_hash(fixture), {})
    assert r["source"]["late_may_june_2009"] == r["categories"]["cleaned"]["rows"] == 2
    assert r["categories"]["cleaned"]["late_may_june_2009"] == 2
