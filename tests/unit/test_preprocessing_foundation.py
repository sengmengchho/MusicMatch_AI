import hashlib
import io
import json
from dataclasses import replace

import pyarrow as pa
import pytest
import yaml

from ml.preprocessing.config import load_config
from ml.preprocessing.io import publish, read_chunks, report_path
from ml.preprocessing.pipeline import ROOT, run
from ml.preprocessing.schemas import RAW, SCHEMAS, validate_table


@pytest.fixture
def project(tmp_path):
    settings = yaml.safe_load((ROOT / "configs/preprocessing.yaml").read_bytes())
    settings["resources"].update(chunk_rows=4, benchmark_rows=23)
    path = tmp_path / "preprocessing.yaml"
    path.write_text(yaml.safe_dump(settings))
    fixture = tmp_path / settings["paths"]["fixture"]
    fixture.parent.mkdir(parents=True)
    fixture.write_bytes((ROOT / settings["paths"]["fixture"]).read_bytes())
    return path, tmp_path


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("seed", 0),
        ("schema_version", "2"),
        ("raw_columns", ["a"]),
        ("schemas", []),
        ("policy", {}),
        ("resources", {}),
        ("raw_sha256", {}),
        ("paths", []),
    ],
)
def test_reject_invalid_config(project, key, value):
    path, root = project
    settings = yaml.safe_load(path.read_bytes())
    settings[key] = value
    path.write_text(yaml.safe_dump(settings))
    with pytest.raises(ValueError):
        load_config(path, root)


@pytest.mark.parametrize("size", [0, -1, 100001, True])
def test_resource_bounds(project, size):
    path, root = project
    settings = yaml.safe_load(path.read_bytes())
    settings["resources"]["chunk_rows"] = size
    path.write_text(yaml.safe_dump(settings))
    with pytest.raises(ValueError):
        load_config(path, root)


def test_fixture_coverage_and_physical_lines(project):
    config = load_config(*project)
    with config.fixture.open("rb") as stream:
        batches = list(read_chunks(stream, 4, 1024))
    assert [len(b) for b in batches] == [4, 4, 4, 1]
    rows = [r for b in batches for r in b]
    assert [n for n, _ in rows] == list(range(1, 14))
    fields = [r for _, r in rows]
    assert fields[0] == fields[1]
    assert fields[0][:4] == fields[2][:4] and fields[0][4] != fields[2][4]
    assert fields[0][4:] == fields[3][4:] and fields[0][1] != fields[3][1]
    assert fields[4][2] == fields[4][4] == ""
    assert "Ã" in fields[5][3] and "\x01" in fields[6][5]
    assert fields[7][1] == fields[8][1]
    assert fields[10][0] not in {row[0] for row in fields[:10]}
    assert fields[10][5] not in {row[5] for row in fields[:10]}
    assert [r[1][:4] for r in fields[-2:]] == ["2010", "2013"]


@pytest.mark.parametrize("payload", [b"short\n", b"\xff\n", b"x" * 100])
def test_bad_record_reports_location_without_data(payload):
    with pytest.raises(ValueError, match="(?i)line 1"):
        list(read_chunks(io.BytesIO(payload), 2, 32))


def test_validate_all_contracts_and_reject_missing_required_value():
    for name, schema in SCHEMAS.items():
        validate_table(name, pa.Table.from_pylist([], schema=schema))
    bad = pa.Table.from_pylist([{k: None for k in RAW.names}], schema=RAW)
    with pytest.raises(ValueError, match="Missing required"):
        validate_table("raw", bad)
    with pytest.raises(ValueError, match="schema"):
        validate_table("processed", bad)


def test_manifest_rebuild_and_failure_preserves_last_result(project):
    path, root = project
    cfg = load_config(path, root)
    a = run(path, root)
    b = run(path, root)
    fixture = cfg.fixture.read_bytes()
    assert a["fixture_sha256"] == hashlib.sha256(fixture).hexdigest()
    expected = fixture + b"".join(fixture.splitlines(keepends=True)[:10])
    assert a["first_pass"]["canonical_sha256"] == hashlib.sha256(expected).hexdigest()
    assert b["second_pass"]["canonical_sha256"] == a["first_pass"]["canonical_sha256"]
    assert b["first_pass"]["rows"] == 23 and b["first_pass"]["chunks"] == 6
    assert json.loads(cfg.report.read_text()) == b
    snapshot = cfg.report.read_bytes()
    cfg.fixture.write_bytes(b"bad fixture\n")
    with pytest.raises(ValueError):
        run(path, root)
    with pytest.raises(TypeError):
        publish(cfg, {"invalid": object()})
    assert cfg.report.read_bytes() == snapshot
    assert list(cfg.report.parent.glob(".foundation-*")) == []


def test_reject_raw_collision_and_redirected_output(project):
    cfg = load_config(*project)
    cfg.raw_dir.mkdir(parents=True)
    raw = cfg.raw_dir / "private.json"
    raw.write_bytes(b"original")
    for target in [raw, cfg.fixture, cfg.root / "artifacts/metrics/metadata_pilot.json"]:
        with pytest.raises(ValueError):
            report_path(replace(cfg, report=target))
    cfg.report.parent.mkdir(parents=True)
    cfg.report.symlink_to(raw)
    with pytest.raises(ValueError):
        publish(cfg, {})
    assert raw.read_bytes() == b"original"


def test_symlinked_fixture_cannot_read_raw(project):
    path, root = project
    cfg = load_config(path, root)
    cfg.fixture.unlink()
    cfg.fixture.symlink_to(cfg.raw_dir / "private.tsv")
    with pytest.raises(ValueError, match="synthetic"):
        load_config(path, root)


def test_byte_budget_flushes_before_row_limit():
    line = b"a\tb\tc\td\te\tf\n"
    result = list(read_chunks(io.BytesIO(line * 5), 100, len(line), 2 * len(line)))
    assert [len(chunk) for chunk in result] == [2, 2, 1]
