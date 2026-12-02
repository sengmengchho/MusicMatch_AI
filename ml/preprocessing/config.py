"""Load the approved v1 configuration. Paths are relative to the repository root."""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from ml.data_collection.verify_dataset import EVENT_COLUMNS, REQUIRED_FILES
from ml.preprocessing.schemas import SCHEMAS

APPROVED = {
    "exact_duplicates": "retain_first_byte_verified_copy",
    "repeated_listens": "retain",
    "text": "preserve_original_and_flag",
    "isolated_2010_2013": "quarantine_primary",
    "identity_namespaces": ["recording_mbid", "artist_track_tuple"],
    "fallback_normalization": "NFC_trim_preserve_case",
    "conflicting_ids": "keep_distinct",
    "split": "global_utc_equal_times_together",
    "proportions": [0.8, 0.1, 0.1],
    "minimum_training_support": {"user": 1, "item": 1},
    "metadata": ["artist_name", "track_name", "optional_cached_genres", "optional_cached_tags"],
}


@dataclass(frozen=True)
class Config:
    root: Path
    raw_dir: Path
    fixture: Path
    report: Path
    sha256: str
    settings: dict


def load_config(path: Path, root: Path) -> Config:
    root = root.resolve()
    data = path.read_bytes()
    cfg = yaml.safe_load(data)
    if not isinstance(cfg, dict):
        raise ValueError("Expected a YAML mapping")
    required = {
        "version",
        "schema_version",
        "policy_version",
        "seed",
        "paths",
        "schemas",
        "raw_columns",
        "raw_sha256",
        "policy",
        "resources",
    }
    if set(cfg) != required or (cfg["version"], cfg["schema_version"]) != ("1.0", "1.0"):
        raise ValueError("Invalid configuration keys or version")
    if (
        cfg["policy_version"] != "phase2-approved-v1"
        or cfg["seed"] != 42
        or json.dumps(cfg["policy"], sort_keys=True) != json.dumps(APPROVED, sort_keys=True)
    ):
        raise ValueError("Configuration does not match the approved v1 policy")
    if cfg["raw_columns"] != list(EVENT_COLUMNS) or cfg["schemas"] != list(SCHEMAS):
        raise ValueError("Invalid schema contract")
    hashes = cfg["raw_sha256"]
    if (
        not isinstance(hashes, dict)
        or set(hashes) != set(REQUIRED_FILES)
        or not all(isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v) for v in hashes.values())
    ):
        raise ValueError("Expected the three SHA-256 baselines")
    limits = {
        "workers": 1,
        "chunk_rows": 100_000,
        "chunk_bytes": 16 * 1024**2,
        "benchmark_rows": 200_000,
        "max_record_bytes": 65_536,
        "target_rss_mib": 4096,
        "planned_free_disk_gib": 30,
    }
    resources = cfg["resources"]
    if (
        not isinstance(resources, dict)
        or set(resources) != set(limits)
        or any(
            type(resources[k]) is not int or not 1 <= resources[k] <= cap
            for k, cap in limits.items()
        )
    ):
        raise ValueError("Invalid or unbounded resource settings")
    if resources["chunk_bytes"] < resources["max_record_bytes"]:
        raise ValueError("Chunk byte budget must fit one record")
    paths = cfg["paths"]
    if not isinstance(paths, dict) or set(paths) != {"fixture", "raw_dir", "report"}:
        raise ValueError("Invalid path settings")
    if not all(isinstance(v, str) and not Path(v).is_absolute() for v in paths.values()):
        raise ValueError("Use repository-relative paths")
    fixture = (root / paths["fixture"]).resolve()
    raw = (root / paths["raw_dir"]).resolve()
    if not fixture.is_relative_to(root / "tests/fixtures/preprocessing"):
        raise ValueError("Benchmark input must be a synthetic fixture")
    if not raw.is_relative_to(root / "data/raw"):
        raise ValueError("Invalid raw dataset location")
    return Config(root, raw, fixture, root / paths["report"], hashlib.sha256(data).hexdigest(), cfg)
