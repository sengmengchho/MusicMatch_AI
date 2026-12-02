"""Step 3.4: chronological, leakage-safe event partitions."""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import time
import uuid
from contextlib import ExitStack
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from ml.preprocessing.cleaning import file_hash, logical_update, rss
from ml.preprocessing.config import load_config
from ml.preprocessing.pipeline import ROOT
from ml.preprocessing.schemas import IDENTITY, validate_table

SPLITS = ("train", "validation", "test")
TARGET_PROPORTIONS = (0.8, 0.1, 0.1)
COLD_CATEGORIES = ("warm", "cold_user", "cold_item", "both_cold")
READ_BATCH_ROWS = 32_768
TIMESTAMP_COLUMNS = ["timestamp_utc", "source_line"]


def iter_identity(path: Path, config, columns: list[str] | None = None, batch_rows=None):
    """Yield checksum-verified identity batches, optionally projecting columns."""
    reader = pq.ParquetFile(path, page_checksum_verification=True)
    rows = config.settings["resources"]["chunk_rows"]
    if batch_rows is not None:
        rows = min(rows, batch_rows)
    rows = min(rows, READ_BATCH_ROWS)
    for batch in reader.iter_batches(batch_size=rows, columns=columns):
        table = pa.Table.from_batches([batch])
        if columns is None:
            table = table.cast(IDENTITY, safe=True)
        yield table


def epoch_seconds(array: pa.ChunkedArray | pa.Array) -> np.ndarray:
    """Return strict UTC epoch seconds without timezone-aware Python objects."""
    cast = pc.cast(pc.cast(array, pa.timestamp("s", tz="UTC")), pa.int64())
    return cast.to_numpy(zero_copy_only=False)


def utc_label(epoch: int) -> str:
    return datetime.fromtimestamp(int(epoch), UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def check_source_order(lines: np.ndarray, previous: int) -> int:
    """Require the published identity stream to remain in source-line order."""
    if lines.size == 0:
        return previous
    if lines[0] <= previous or (lines.size > 1 and np.any(np.diff(lines) <= 0)):
        raise ValueError("Identity input is not in deterministic source-line order")
    return int(lines[-1])


def boundary_plan(
    source: Path,
    config,
    expected_rows: int,
    proportions=TARGET_PROPORTIONS,
    batch_rows=None,
) -> dict:
    """Find inclusive UTC timestamp boundaries using full-timestamp groups."""
    fractions = [Fraction(str(value)) for value in proportions]
    if len(fractions) != 3 or any(value <= 0 for value in fractions):
        raise ValueError("Expected three positive split proportions")
    if sum(fractions) != 1:
        raise ValueError("Split proportions must sum to one")

    timestamps = []
    source_lines = []
    previous = -1
    rows = 0
    for table in iter_identity(source, config, TIMESTAMP_COLUMNS, batch_rows):
        values = epoch_seconds(table["timestamp_utc"])
        lines = table["source_line"].to_numpy(zero_copy_only=False)
        previous = check_source_order(lines, previous)
        timestamps.append(values)
        source_lines.append(lines)
        rows += len(values)
        if rss() > config.settings["resources"]["target_rss_mib"]:
            raise ValueError("Memory limit reached during boundary scan")
    if rows != expected_rows:
        raise ValueError("Identity input row count differs from its manifest")
    if not timestamps:
        raise ValueError("Identity input is empty")

    all_timestamps = np.concatenate(timestamps)
    all_lines = np.concatenate(source_lines)
    unique_timestamps, counts = np.unique(all_timestamps, return_counts=True)
    cumulative = np.cumsum(counts, dtype=np.int64)
    target_train = math.ceil(fractions[0] * rows)
    target_ninety = math.ceil((fractions[0] + fractions[1]) * rows)
    train_index = int(np.searchsorted(cumulative, target_train, side="left"))
    if train_index >= unique_timestamps.size:
        raise ValueError("Training boundary is outside the timestamp range")
    validation_index = int(np.searchsorted(cumulative, target_ninety, side="left"))
    validation_index = max(validation_index, train_index + 1)
    if validation_index >= unique_timestamps.size:
        raise ValueError("Cannot form three nonempty chronological partitions")

    train_rows = int(cumulative[train_index])
    validation_rows = int(cumulative[validation_index] - cumulative[train_index])
    test_rows = int(rows - cumulative[validation_index])
    if min(train_rows, validation_rows, test_rows) <= 0:
        raise ValueError("Cannot form three nonempty chronological partitions")

    return {
        "target_proportions": {
            split: float(fractions[index]) for index, split in enumerate(SPLITS)
        },
        "target_counts": {
            "train": target_train,
            "train_plus_validation": target_ninety,
        },
        "counts": {
            "train": train_rows,
            "validation": validation_rows,
            "test": test_rows,
        },
        "proportions": {
            "train": train_rows / rows,
            "validation": validation_rows / rows,
            "test": test_rows / rows,
        },
        "train_end_epoch": int(unique_timestamps[train_index]),
        "validation_end_epoch": int(unique_timestamps[validation_index]),
        "train_end_utc": utc_label(unique_timestamps[train_index]),
        "validation_end_utc": utc_label(unique_timestamps[validation_index]),
        "first_utc": utc_label(unique_timestamps[0]),
        "last_utc": utc_label(unique_timestamps[-1]),
        "distinct_timestamps": int(unique_timestamps.size),
        "events_at_train_boundary": int(counts[train_index]),
        "events_at_validation_boundary": int(counts[validation_index]),
        "_source_lines": all_lines,
    }


def split_for(timestamp: int, plan: dict) -> str:
    if timestamp <= plan["train_end_epoch"]:
        return "train"
    if timestamp <= plan["validation_end_epoch"]:
        return "validation"
    return "test"


def training_catalog(source: Path, config, plan: dict, expected_rows: int) -> dict:
    """Build user/item eligibility from training rows only, with support one."""
    users = set()
    items = set()
    events = 0
    events_without_item = 0
    for table in iter_identity(
        source, config, ["timestamp_utc", "user_id", "recording_key"]
    ):
        timestamps = epoch_seconds(table["timestamp_utc"])
        mask = timestamps <= plan["train_end_epoch"]
        if not np.any(mask):
            continue
        selected = table.filter(pa.array(mask))
        events += len(selected)
        users.update(selected["user_id"].to_pylist())
        keys = selected["recording_key"]
        items.update(value for value in keys.to_pylist() if value is not None)
        events_without_item += keys.null_count
        if rss() > config.settings["resources"]["target_rss_mib"]:
            raise ValueError("Memory limit reached during training catalog scan")
    if events != plan["counts"]["train"]:
        raise ValueError("Training catalog scan does not match the split plan")
    if events + (expected_rows - events) != expected_rows:
        raise ValueError("Training catalog row accounting failed")
    return {
        "users": users,
        "items": items,
        "events": events,
        "events_without_item": events_without_item,
        "minimum_support": {"user": 1, "item": 1},
    }


def empty_split_stats() -> dict:
    return {
        "rows": 0,
        "min_epoch": None,
        "max_epoch": None,
        "min_line": None,
        "max_line": None,
        "namespace_events": dict.fromkeys(("recording_mbid", "artist_track_tuple"), 0),
        "cold_start_events": dict.fromkeys(COLD_CATEGORIES, 0),
    }


def add_namespaces(stats: dict, table: pa.Table) -> None:
    counts = pc.value_counts(table["identity_namespace"]).to_pylist()
    for record in counts:
        stats["namespace_events"][record["values"]] += int(record["counts"])


def observe_rows(stats: dict, table: pa.Table) -> None:
    timestamps = epoch_seconds(table["timestamp_utc"])
    lines = table["source_line"].to_numpy(zero_copy_only=False)
    low = int(timestamps.min())
    high = int(timestamps.max())
    stats["min_epoch"] = low if stats["min_epoch"] is None else min(stats["min_epoch"], low)
    stats["max_epoch"] = high if stats["max_epoch"] is None else max(stats["max_epoch"], high)
    stats["min_line"] = int(lines[0]) if stats["min_line"] is None else stats["min_line"]
    stats["max_line"] = int(lines[-1])
    stats["rows"] += len(table)


def cold_masks(table: pa.Table, users: pa.Array, items: pa.Array) -> dict:
    user_seen = pc.fill_null(pc.is_in(table["user_id"], value_set=users), False)
    item_seen = pc.fill_null(pc.is_in(table["recording_key"], value_set=items), False)
    return {
        "warm": pc.and_(user_seen, item_seen),
        "cold_user": pc.and_(pc.invert(user_seen), item_seen),
        "cold_item": pc.and_(user_seen, pc.invert(item_seen)),
        "both_cold": pc.and_(pc.invert(user_seen), pc.invert(item_seen)),
    }


def split_summary(name: str, stats: dict, users: set, items: set, catalog: dict, total: int):
    summary = {
        "rows": stats["rows"],
        "actual_proportion": stats["rows"] / total,
        "min_utc": utc_label(stats["min_epoch"]),
        "max_utc": utc_label(stats["max_epoch"]),
        "min_epoch": stats["min_epoch"],
        "max_epoch": stats["max_epoch"],
        "source_line_min": stats["min_line"],
        "source_line_max": stats["max_line"],
        "distinct_users": len(users),
        "distinct_items": len(items),
        "warm_users": len(users & catalog["users"]),
        "warm_items": len(items & catalog["items"]),
        "unseen_users": len(users - catalog["users"]),
        "unseen_items": len(items - catalog["items"]),
        "namespace_events": stats["namespace_events"],
        "cold_start_events": stats["cold_start_events"],
        "candidate_eligible_events": stats["cold_start_events"]["warm"]
        + stats["cold_start_events"]["cold_user"],
        "unreachable_events": stats["cold_start_events"]["cold_item"]
        + stats["cold_start_events"]["both_cold"],
    }
    if name == "train":
        summary["cold_start_events"] = {
            "warm": stats["rows"],
            "cold_user": 0,
            "cold_item": 0,
            "both_cold": 0,
        }
        summary["candidate_eligible_events"] = stats["rows"]
        summary["unreachable_events"] = 0
    return summary


def readback_partition(
    path: Path, expected_schema, expected_digest: bytes, expected_rows: int
) -> tuple[int, np.ndarray]:
    reader = pq.ParquetFile(path, page_checksum_verification=True)
    if reader.schema_arrow.names != expected_schema.names:
        raise ValueError(f"Unexpected Parquet columns in {path.name}")
    digest = hashlib.sha256()
    lines = []
    rows = 0
    for batch in reader.iter_batches(batch_size=READ_BATCH_ROWS):
        table = pa.Table.from_batches([batch]).cast(expected_schema, safe=True)
        validate_table("identity_resolved", table)
        logical_update(digest, table)
        lines.append(table["source_line"].to_numpy(zero_copy_only=False))
        rows += len(table)
    if rows != expected_rows:
        raise ValueError(f"Readback row count mismatch in {path.name}")
    if digest.digest() != expected_digest:
        raise ValueError(f"Readback digest mismatch in {path.name}")
    return rows, np.concatenate(lines)


def partition(
    source: Path,
    outputs: dict[str, Path],
    config,
    plan: dict,
    catalog: dict,
    expected_rows: int,
) -> dict:
    """Write three identity-schema partitions and verify them independently."""
    start = time.monotonic()
    limits = config.settings["resources"]
    stats = {name: empty_split_stats() for name in SPLITS}
    digests = {name: hashlib.sha256() for name in SPLITS}
    users = {name: set() for name in SPLITS}
    items = {name: set() for name in SPLITS}
    train_users = pa.array(list(catalog["users"]), type=pa.string())
    train_items = pa.array(list(catalog["items"]), type=pa.string())
    previous = -1
    with ExitStack() as stack:
        writers = {
            name: stack.enter_context(
                pq.ParquetWriter(
                    outputs[name],
                    IDENTITY,
                    compression="zstd",
                    write_page_checksum=True,
                )
            )
            for name in SPLITS
        }
        for table in iter_identity(source, config):
            lines = table["source_line"].to_numpy(zero_copy_only=False)
            previous = check_source_order(lines, previous)
            timestamps = epoch_seconds(table["timestamp_utc"])
            masks = {
                "train": timestamps <= plan["train_end_epoch"],
                "validation": (timestamps > plan["train_end_epoch"])
                & (timestamps <= plan["validation_end_epoch"]),
                "test": timestamps > plan["validation_end_epoch"],
            }
            for name in SPLITS:
                mask = masks[name]
                if not np.any(mask):
                    continue
                selected = table.filter(pa.array(mask))
                validate_table("identity_resolved", selected)
                writers[name].write_table(selected)
                logical_update(digests[name], selected)
                observe_rows(stats[name], selected)
                add_namespaces(stats[name], selected)
                users[name].update(selected["user_id"].to_pylist())
                items[name].update(
                    value
                    for value in selected["recording_key"].to_pylist()
                    if value is not None
                )
                if name != "train":
                    masks_by_category = cold_masks(selected, train_users, train_items)
                    for category, category_mask in masks_by_category.items():
                        stats[name]["cold_start_events"][category] += int(
                            pc.sum(category_mask).as_py() or 0
                        )
            if rss() > limits["target_rss_mib"]:
                raise ValueError("Memory limit reached during split writing")
    write_seconds = time.monotonic() - start

    if sum(stats[name]["rows"] for name in SPLITS) != expected_rows:
        raise ValueError("Split output rows do not reconcile with the source")

    start = time.monotonic()
    output_lines = []
    for name in SPLITS:
        rows, lines = readback_partition(
            outputs[name],
            IDENTITY,
            digests[name].digest(),
            stats[name]["rows"],
        )
        stats[name]["rows"] = rows
        output_lines.append(lines)
    combined_lines = np.sort(np.concatenate(output_lines))
    if not np.array_equal(combined_lines, plan["_source_lines"]):
        raise ValueError("Split source lines do not cover the identity input exactly")
    readback_seconds = time.monotonic() - start

    summaries = {
        name: split_summary(name, stats[name], users[name], items[name], catalog, expected_rows)
        for name in SPLITS
    }
    if summaries["train"]["max_epoch"] != plan["train_end_epoch"]:
        raise ValueError("Training rows do not end at the approved boundary")
    if summaries["validation"]["max_epoch"] != plan["validation_end_epoch"]:
        raise ValueError("Validation rows do not end at the approved boundary")
    if summaries["train"]["max_epoch"] >= summaries["validation"]["min_epoch"]:
        raise ValueError("Training and validation timestamps overlap")
    if summaries["validation"]["max_epoch"] >= summaries["test"]["min_epoch"]:
        raise ValueError("Validation and test timestamps overlap")

    overlap = {
        "users": {
            "train_validation": len(users["train"] & users["validation"]),
            "train_test": len(users["train"] & users["test"]),
            "validation_test": len(users["validation"] & users["test"]),
        },
        "items": {
            "train_validation": len(items["train"] & items["validation"]),
            "train_test": len(items["train"] & items["test"]),
            "validation_test": len(items["validation"] & items["test"]),
        },
    }
    line_digest = hashlib.sha256(combined_lines.tobytes()).hexdigest()
    elapsed = write_seconds + readback_seconds
    return {
        "splits": summaries,
        "overlap": overlap,
        "accounting": {
            "source_rows": expected_rows,
            "split_row_sum": sum(summaries[name]["rows"] for name in SPLITS),
            "catalog_training_rows": catalog["events"],
            "catalog_training_items": len(catalog["items"]),
            "catalog_training_users": len(catalog["users"]),
            "catalog_training_events_without_item": catalog["events_without_item"],
            "source_line_coverage_sha256": line_digest,
        },
        "digests": {name: digests[name].hexdigest() for name in SPLITS},
        "timings": {
            "write_seconds": write_seconds,
            "readback_seconds": readback_seconds,
            "total_seconds": elapsed,
        },
        "rows_per_second": expected_rows / elapsed,
        "peak_rss_mib": rss(),
    }


def validate_run(result: dict, expected_rows: int, plan: dict) -> None:
    counts = {name: result["splits"][name]["rows"] for name in SPLITS}
    if counts != plan["counts"] or sum(counts.values()) != expected_rows:
        raise ValueError("Split counts do not reconcile with the boundary plan")
    if result["accounting"]["split_row_sum"] != expected_rows:
        raise ValueError("Split accounting does not reconcile")
    if any(counts[name] <= 0 for name in SPLITS):
        raise ValueError("Chronological split produced an empty partition")
    for name in ("validation", "test"):
        cold = result["splits"][name]["cold_start_events"]
        if sum(cold.values()) != counts[name]:
            raise ValueError(f"{name} cold-start categories do not reconcile")
    if result["splits"]["train"]["unseen_users"] or result["splits"]["train"]["unseen_items"]:
        raise ValueError("Training rows contain items outside the training catalog")


def publish_run(
    config, source: Path, expected_rows: int, source_hash: str, source_manifest: dict
) -> dict:
    """Publish one split generation and switch the manifest only after validation."""
    root = config.root
    started = time.monotonic()
    token = uuid.uuid4().hex
    output_dir = root / "data/processed/splits"
    outputs = {name: output_dir / f"{name}-{token}.parquet" for name in SPLITS}
    partials = {name: output_dir / f".{token}.{name}.tmp" for name in SPLITS}
    manifest = root / "artifacts/metrics/chronological_splitting.json"
    temporary_manifest = manifest.with_name(f".{token}.tmp")
    for path in (*outputs.values(), *partials.values(), manifest):
        if path != path.resolve() or path.is_relative_to(config.raw_dir):
            raise ValueError("Unsafe split output path")
        path.parent.mkdir(parents=True, exist_ok=True)

    try:
        boundary_start = time.monotonic()
        plan = boundary_plan(source, config, expected_rows)
        boundary_seconds = time.monotonic() - boundary_start
        catalog_start = time.monotonic()
        catalog = training_catalog(source, config, plan, expected_rows)
        catalog_seconds = time.monotonic() - catalog_start
        result = partition(source, partials, config, plan, catalog, expected_rows)
        validate_run(result, expected_rows, plan)
        publication_start = time.monotonic()
        if file_hash(source) != source_hash:
            raise ValueError("Identity input changed during chronological splitting")
        for name in SPLITS:
            os.replace(partials[name], outputs[name])
        result.update(
            step="3.4",
            source={
                "path": str(source.relative_to(root)),
                "rows": expected_rows,
                "file_sha256": source_hash,
                "manifest": "artifacts/metrics/song_identity.json",
                "manifest_step": source_manifest.get("step"),
                "manifest_created_utc": source_manifest.get("created_utc"),
            },
            configuration_sha256=config.sha256,
            created_utc=datetime.now(UTC).isoformat(),
            policy=config.settings["policy_version"],
            split_policy={
                "kind": "global_utc_equal_times_together",
                "target_proportions": plan["target_proportions"],
                "minimum_training_support": {"user": 1, "item": 1},
                "boundary_semantics": (
                    "train through the 80% timestamp inclusive; validation after it "
                    "through the 90% timestamp inclusive; test after the 90% timestamp"
                ),
                "eligibility_source": "training_only",
                "validation_role": "tuning only",
                "test_role": "frozen-model evaluation only",
                "quality_flags_used_as_features": False,
                "cold_start_categories": {
                    "warm": "user and item both in the training catalog",
                    "cold_user": "user absent from training; item in the training catalog",
                    "cold_item": "user in training; item absent from the training catalog",
                    "both_cold": "neither user nor item in the training catalog",
                },
                "candidate_eligible_events": "warm + cold_user (known training user)",
                "unreachable_events": "cold_item + both_cold (no training item index)",
            },
        )
        result["boundaries"] = {
            key: value for key, value in plan.items() if not key.startswith("_")
        }
        result["outputs"] = {
            name: {
                "path": str(outputs[name].relative_to(root)),
                "bytes": outputs[name].stat().st_size,
                "rows": result["splits"][name]["rows"],
                "file_sha256": file_hash(outputs[name]),
            }
            for name in SPLITS
        }
        publication_seconds = time.monotonic() - publication_start
        total_seconds = time.monotonic() - started
        result["timings"].update(
            boundary_seconds=boundary_seconds,
            catalog_seconds=catalog_seconds,
            publication_seconds=publication_seconds,
            total_seconds=total_seconds,
        )
        result["seconds"] = total_seconds
        result["rows_per_second"] = expected_rows / total_seconds
        result["peak_rss_mib"] = rss()
        total_bytes = sum(item["bytes"] for item in result["outputs"].values())
        result["storage"] = {
            "input_bytes": source.stat().st_size,
            "split_bytes": total_bytes,
            "split_mib": total_bytes / 2**20,
            "compression": "zstd",
            "page_checksums": True,
        }
        result["schema"] = {
            "name": "identity_resolved",
            "fields": [
                {"name": field.name, "type": str(field.type), "nullable": field.nullable}
                for field in IDENTITY
            ],
        }
        result["pyarrow"] = pa.__version__
        result["implementation_sha256"] = file_hash(Path(__file__))
        temporary_manifest.write_text(
            json.dumps(result, indent=2, allow_nan=False) + "\n"
        )
        os.replace(temporary_manifest, manifest)
    except BaseException:
        for path in (*partials.values(), *outputs.values()):
            path.unlink(missing_ok=True)
        raise
    finally:
        temporary_manifest.unlink(missing_ok=True)
    return result


def verify_previous_inputs(config, identity_manifest: dict) -> tuple[Path, int]:
    baseline = config.settings["raw_sha256"]
    for name, digest in baseline.items():
        if file_hash(config.raw_dir / name) != digest:
            raise ValueError("Raw integrity mismatch")
    cleaning_path = config.root / "artifacts/metrics/data_cleaning.json"
    cleaning = json.loads(cleaning_path.read_text())
    cleaned = cleaning["outputs"]["cleaned"]
    cleaned_path = (config.root / cleaned["path"]).resolve()
    if not cleaned_path.is_relative_to(config.root / "data/interim/cleaned"):
        raise ValueError("Unsafe cleaned input path")
    if not cleaned_path.is_file() or file_hash(cleaned_path) != cleaned["file_sha256"]:
        raise ValueError("Cleaned Parquet integrity mismatch")
    source = (config.root / identity_manifest["output"]["path"]).resolve()
    if not source.is_relative_to(config.root / "data/interim/identity_resolved"):
        raise ValueError("Unsafe identity input path")
    if not source.is_file() or file_hash(source) != identity_manifest["output"]["file_sha256"]:
        raise ValueError("Identity Parquet integrity mismatch")
    expected_rows = identity_manifest["source"]["rows"]
    if identity_manifest["events"]["rows"] != expected_rows:
        raise ValueError("Identity manifest row counts do not match")
    return source, expected_rows


def main() -> None:
    config = load_config(ROOT / "configs/preprocessing.yaml", ROOT)
    manifest_path = ROOT / "artifacts/metrics/song_identity.json"
    identity_manifest = json.loads(manifest_path.read_text())
    source, expected_rows = verify_previous_inputs(config, identity_manifest)
    if (
        shutil.disk_usage(ROOT).free
        < config.settings["resources"]["planned_free_disk_gib"] * 2**30
    ):
        raise ValueError("Insufficient free disk")
    result = publish_run(
        config,
        source,
        expected_rows,
        identity_manifest["output"]["file_sha256"],
        identity_manifest,
    )
    counts = result["boundaries"]["counts"]
    print(
        "Published",
        result["boundaries"]["train_end_utc"],
        result["boundaries"]["validation_end_utc"],
        counts,
        flush=True,
    )


if __name__ == "__main__":
    main()
