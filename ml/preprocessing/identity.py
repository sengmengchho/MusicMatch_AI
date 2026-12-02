"""Step 3.3: assign deterministic, namespace-separated song identity keys."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
import unicodedata
import uuid
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from ml.data_collection.audit_dataset import is_blank, is_uuid
from ml.preprocessing.cleaning import file_hash, logical_update, rss
from ml.preprocessing.config import load_config
from ml.preprocessing.pipeline import ROOT
from ml.preprocessing.schemas import CLEANED, IDENTITY, validate_table

NAMESPACES = ("recording_mbid", "artist_track_tuple")
MBID_PREFIX = "recording_mbid:v1:"
FALLBACK_PREFIX = "artist_track_tuple:v1:"
ARTIST_PREFIX = "artist_name:v1:"
TITLE_PREFIX = "track_name:v1:"
IDENTITY_FLAGS = (
    "identity_invalid_recording_mbid",
    "identity_unusable_fallback_name",
    "identity_mbid_multiple_artist_title",
    "identity_pair_multiple_recording_mbids",
    "identity_fallback_pair_seen_with_mbid",
)
INPUT_COLUMNS = ("artist_mbid", "artist_name", "track_mbid", "track_name")
STABLE_SOURCE_NAMES = tuple(name for name in CLEANED.names if name != "quality_flags")
READ_BATCH_ROWS = 32_768


def canonical_mbid(value: str) -> str | None:
    """Return lowercase canonical UUID spelling, or None for a missing/invalid value."""
    return value.lower() if is_uuid(value) else None


def normalize_name(value: str) -> str:
    """Apply the approved fallback normalization: Unicode NFC and trimmed outer space."""
    return unicodedata.normalize("NFC", value).strip()


def framed_hash(parts: tuple[str, ...]) -> str:
    """Hash length-prefixed UTF-8 components so component boundaries cannot collide."""
    digest = hashlib.sha256()
    for part in parts:
        raw = part.encode("utf-8")
        digest.update(len(raw).to_bytes(8, "big"))
        digest.update(raw)
    return digest.hexdigest()


def name_key(prefix: str, value: str) -> str:
    return f"{prefix}{framed_hash((value,))}"


def fallback_key(artist: str, title: str) -> str:
    return f"{FALLBACK_PREFIX}{framed_hash((artist, title))}"


def identity_parts(
    artist_mbid: str, artist_name: str, track_mbid: str, track_name: str
) -> tuple[str, str | None, str | None, str | None, str, str, str | None, bool]:
    """Return namespace, recording key, artist key, title key and analysis components."""
    artist = normalize_name(artist_name)
    title = normalize_name(track_name)
    usable_pair = bool(artist and title)
    recording = canonical_mbid(track_mbid)
    if recording is not None:
        namespace = NAMESPACES[0]
        recording_key = f"{MBID_PREFIX}{recording}"
    else:
        namespace = NAMESPACES[1]
        recording_key = fallback_key(artist, title) if usable_pair else None
    artist_key = name_key(ARTIST_PREFIX, artist) if artist else None
    title_key = name_key(TITLE_PREFIX, title) if title else None
    return (
        namespace,
        recording_key,
        artist_key,
        title_key,
        artist,
        title,
        recording,
        usable_pair,
    )


def iter_cleaned(path: Path, config, columns: list[str] | None = None):
    """Yield private cleaned batches, optionally projecting only identity columns."""
    reader = pq.ParquetFile(path, page_checksum_verification=True)
    batch_size = min(config.settings["resources"]["chunk_rows"], READ_BATCH_ROWS)
    for batch in reader.iter_batches(batch_size=batch_size, columns=columns):
        table = pa.Table.from_batches([batch])
        if columns is None:
            table = table.cast(CLEANED, safe=True)
        yield table


def empty_analysis() -> dict:
    return {
        "events": 0,
        "mbid_events": 0,
        "fallback_events": 0,
        "missing_mbid_events": 0,
        "invalid_mbid_events": 0,
        "unusable_pair_events": 0,
        "events_without_key": 0,
        "artist_names": set(),
        "artist_ids": set(),
        "valid_mbids": set(),
        "pairs_all": set(),
        "pairs_seen_with_mbid": set(),
        "fallback_pairs": set(),
        "artist_id_first_name": {},
        "artist_name_first_id": {},
        "artist_id_conflicts": set(),
        "artist_name_conflicts": set(),
        "pair_first_mbid": {},
        "pairs_multiple_mbids": set(),
        "mbid_first_pair": {},
        "mbids_multiple_pairs": set(),
    }


def analyze(source: Path, config) -> dict:
    """Scan every cleaned row and build exact catalog and ambiguity structures."""
    analysis = empty_analysis()
    for table in iter_cleaned(source, config, list(INPUT_COLUMNS)):
        columns = [table[name].to_pylist() for name in INPUT_COLUMNS]
        for artist_mbid, artist_name, track_mbid, track_name in zip(*columns, strict=True):
            analysis["events"] += 1
            artist = normalize_name(artist_name)
            title = normalize_name(track_name)
            usable_pair = bool(artist and title)
            recording = canonical_mbid(track_mbid)
            if artist:
                analysis["artist_names"].add(artist)
            if artist_mbid and artist:
                analysis["artist_ids"].add(artist_mbid)
                previous = analysis["artist_id_first_name"].setdefault(artist_mbid, artist)
                if previous != artist:
                    analysis["artist_id_conflicts"].add(artist_mbid)
                previous = analysis["artist_name_first_id"].setdefault(artist, artist_mbid)
                if previous != artist_mbid:
                    analysis["artist_name_conflicts"].add(artist)
            if is_blank(track_mbid):
                analysis["missing_mbid_events"] += 1
            elif recording is None:
                analysis["invalid_mbid_events"] += 1
            if not usable_pair:
                analysis["unusable_pair_events"] += 1
            if recording is None:
                analysis["fallback_events"] += 1
                if usable_pair:
                    pair = (artist, title)
                    analysis["pairs_all"].add(pair)
                    analysis["fallback_pairs"].add(pair)
                else:
                    analysis["events_without_key"] += 1
                continue
            analysis["mbid_events"] += 1
            analysis["valid_mbids"].add(recording)
            if not usable_pair:
                continue
            pair = (artist, title)
            analysis["pairs_all"].add(pair)
            analysis["pairs_seen_with_mbid"].add(pair)
            previous = analysis["pair_first_mbid"].setdefault(pair, recording)
            if previous != recording:
                analysis["pairs_multiple_mbids"].add(pair)
            previous = analysis["mbid_first_pair"].setdefault(recording, pair)
            if previous != pair:
                analysis["mbids_multiple_pairs"].add(recording)
    return analysis


def append_flags(existing: list[str], additions: list[str]) -> list[str]:
    flags = list(existing)
    for flag in additions:
        if flag not in flags:
            flags.append(flag)
    return flags


def write_and_readback(
    source: Path, output: Path, config, analysis: dict, expected_rows: int
) -> dict:
    """Write identity rows and prove exact source-column and full-output agreement."""
    start = time.monotonic()
    flag_counts = dict.fromkeys(IDENTITY_FLAGS, 0)
    namespace_counts = dict.fromkeys(NAMESPACES, 0)
    review_events = 0
    rows = 0
    source_digest = hashlib.sha256()
    written_digest = hashlib.sha256()
    written_source_digest = hashlib.sha256()
    pairs_multiple = analysis["pairs_multiple_mbids"]
    seen_with_mbid = analysis["pairs_seen_with_mbid"]
    mbids_multiple = analysis["mbids_multiple_pairs"]
    with ExitStack() as stack:
        writer = stack.enter_context(
            pq.ParquetWriter(
                output,
                IDENTITY,
                compression="zstd",
                write_page_checksum=True,
            )
        )
        for table in iter_cleaned(source, config):
            logical_update(source_digest, table.select(STABLE_SOURCE_NAMES))
            columns = [
                table[name].to_pylist()
                for name in (*INPUT_COLUMNS, "quality_flags")
            ]
            namespace_values = []
            recording_values = []
            artist_values = []
            title_values = []
            flag_values = []
            for (
                artist_mbid,
                artist_name,
                track_mbid,
                track_name,
                existing_flags,
            ) in zip(*columns, strict=True):
                (
                    namespace,
                    recording_key,
                    artist_key,
                    title_key,
                    artist,
                    title,
                    recording,
                    usable_pair,
                ) = identity_parts(artist_mbid, artist_name, track_mbid, track_name)
                pair = (artist, title) if usable_pair else None
                additions = []
                if not is_blank(track_mbid) and recording is None:
                    additions.append(IDENTITY_FLAGS[0])
                if not usable_pair:
                    additions.append(IDENTITY_FLAGS[1])
                if recording is not None and recording in mbids_multiple:
                    additions.append(IDENTITY_FLAGS[2])
                if pair is not None and pair in pairs_multiple:
                    additions.append(IDENTITY_FLAGS[3])
                if recording is None and pair is not None and pair in seen_with_mbid:
                    additions.append(IDENTITY_FLAGS[4])
                flags = append_flags(existing_flags, additions)
                namespace_values.append(namespace)
                recording_values.append(recording_key)
                artist_values.append(artist_key)
                title_values.append(title_key)
                flag_values.append(flags)
                namespace_counts[namespace] += 1
                for flag in additions:
                    flag_counts[flag] += 1
                if additions:
                    review_events += 1
                rows += 1
            out_columns = [
                pa.array(flag_values, type=pa.list_(pa.string()))
                if name == "quality_flags"
                else table[name]
                for name in CLEANED.names
            ]
            out_columns.extend(
                [
                    pa.array(namespace_values, type=pa.string()),
                    pa.array(recording_values, type=pa.string()),
                    pa.array(artist_values, type=pa.string()),
                    pa.array(title_values, type=pa.string()),
                ]
            )
            identity_table = pa.Table.from_arrays(out_columns, schema=IDENTITY)
            validate_table("identity_resolved", identity_table)
            logical_update(written_digest, identity_table)
            logical_update(
                written_source_digest, identity_table.select(STABLE_SOURCE_NAMES)
            )
            writer.write_table(identity_table)
    write_seconds = time.monotonic() - start

    if rows != expected_rows:
        raise ValueError("Identity output row count differs from cleaned input")

    start = time.monotonic()
    read_digest = hashlib.sha256()
    read_source_digest = hashlib.sha256()
    read_rows = 0
    reader = pq.ParquetFile(output, page_checksum_verification=True)
    if reader.schema_arrow.names != IDENTITY.names:
        raise ValueError("Unexpected identity Parquet columns")
    for batch in reader.iter_batches(batch_size=READ_BATCH_ROWS):
        table = pa.Table.from_batches([batch]).cast(IDENTITY, safe=True)
        validate_table("identity_resolved", table)
        logical_update(read_digest, table)
        logical_update(read_source_digest, table.select(STABLE_SOURCE_NAMES))
        read_rows += len(table)
    readback_seconds = time.monotonic() - start
    if read_rows != expected_rows:
        raise ValueError("Identity readback row count mismatch")
    if read_digest.digest() != written_digest.digest():
        raise ValueError("Identity readback differs from written rows")
    if source_digest.digest() != written_source_digest.digest():
        raise ValueError("Cleaned source columns changed during identity publication")
    if written_source_digest.digest() != read_source_digest.digest():
        raise ValueError("Identity readback changed cleaned source columns")
    elapsed = write_seconds + readback_seconds
    return {
        "events": {
            "rows": rows,
            "namespace_events": namespace_counts,
            "with_identity_key": rows - analysis["events_without_key"],
            "without_identity_key": analysis["events_without_key"],
        },
        "identity_flags": flag_counts,
        "events_requiring_identity_review": review_events,
        "digests": {
            "cleaned_source_columns": source_digest.hexdigest(),
            "identity_rows": read_digest.hexdigest(),
        },
        "timings": {
            "write_seconds": write_seconds,
            "readback_seconds": readback_seconds,
            "total_seconds": elapsed,
        },
        "rows_per_second": rows / elapsed,
        "peak_rss_mib": rss(),
    }


def summarize(analysis: dict, published: dict, expected_rows: int) -> dict:
    fallback_seen = analysis["pairs_seen_with_mbid"] & analysis["fallback_pairs"]
    total_keys = len(analysis["valid_mbids"]) + len(analysis["fallback_pairs"])
    collision_bound = total_keys * (total_keys - 1) / (2 * 2**256)
    return {
        "source": {"rows": analysis["events"]},
        "events": published["events"],
        "catalog_before": {
            "normalized_artist_names": len(analysis["artist_names"]),
            "normalized_artist_track_pairs": len(analysis["pairs_all"]),
            "valid_recording_mbids": len(analysis["valid_mbids"]),
            "artist_mbids": len(analysis["artist_ids"]),
            "pairs_seen_with_valid_recording_mbid": len(analysis["pairs_seen_with_mbid"]),
            "pairs_without_valid_recording_mbid": len(analysis["fallback_pairs"]),
            "events_with_valid_recording_mbid": analysis["mbid_events"],
            "events_without_valid_recording_mbid": analysis["fallback_events"],
            "events_missing_recording_mbid": analysis["missing_mbid_events"],
            "events_invalid_recording_mbid": analysis["invalid_mbid_events"],
            "events_without_usable_fallback_names": analysis["unusable_pair_events"],
        },
        "catalog_after": {
            "recording_mbid_namespace_keys": len(analysis["valid_mbids"]),
            "artist_track_tuple_namespace_keys": len(analysis["fallback_pairs"]),
            "namespace_separated_identity_keys": total_keys,
            "events_with_identity_key": published["events"]["with_identity_key"],
            "events_without_identity_key": published["events"]["without_identity_key"],
        },
        "ambiguity": {
            "artist_names_with_multiple_artist_ids": len(
                analysis["artist_name_conflicts"]
            ),
            "artist_ids_with_multiple_artist_names": len(
                analysis["artist_id_conflicts"]
            ),
            "artist_title_pairs_with_multiple_recording_mbids": len(
                analysis["pairs_multiple_mbids"]
            ),
            "recording_mbids_with_multiple_artist_title_pairs": len(
                analysis["mbids_multiple_pairs"]
            ),
            "fallback_pairs_seen_with_any_recording_mbid": len(fallback_seen),
            "events_requiring_identity_review": published[
                "events_requiring_identity_review"
            ],
            "identity_flags": published["identity_flags"],
        },
        "accounting": {
            "source_rows": analysis["events"],
            "output_rows": published["events"]["rows"],
            "namespace_event_sum": sum(published["events"]["namespace_events"].values()),
            "identity_key_sum": total_keys,
            "expected_rows": expected_rows,
        },
        "measurement_exactness": {
            "event_counts": "exact",
            "catalog_counts": "exact over full normalized strings and tuples",
            "ambiguity_group_counts": "exact over full normalized strings and tuples",
            "identity_keys": (
                "SHA-256 over length-prefixed normalized components; unique-key counts "
                "are exact over derived keys"
            ),
            "identity_key_collision_upper_bound": collision_bound,
            "note": (
                "The bound is a model for independent uniform 256-bit hashes, not a "
                "mathematical guarantee; no estimates are used for event or group counts."
            ),
        },
        "digests": published["digests"],
        "timings": published["timings"],
        "seconds": published["timings"]["total_seconds"],
        "rows_per_second": published["rows_per_second"],
        "peak_rss_mib": published["peak_rss_mib"],
    }


def partition(source: Path, output: Path, config, expected_rows: int) -> dict:
    start = time.monotonic()
    analysis = analyze(source, config)
    analysis_seconds = time.monotonic() - start
    if analysis["events"] != expected_rows:
        raise ValueError("Cleaned input row count differs from its manifest")
    output.parent.mkdir(parents=True, exist_ok=True)
    published = write_and_readback(source, output, config, analysis, expected_rows)
    result = summarize(analysis, published, expected_rows)
    result["timings"]["analysis_seconds"] = analysis_seconds
    result["seconds"] = time.monotonic() - start
    result["rows_per_second"] = expected_rows / result["seconds"]
    result["peak_rss_mib"] = rss()
    return result


def validate_run(result: dict, expected_rows: int) -> None:
    accounting = result["accounting"]
    if (
        accounting["source_rows"] != expected_rows
        or accounting["output_rows"] != expected_rows
        or accounting["namespace_event_sum"] != expected_rows
        or accounting["expected_rows"] != expected_rows
    ):
        raise ValueError("Identity accounting does not reconcile")
    if result["events"]["without_identity_key"] != accounting["source_rows"] - (
        result["events"]["with_identity_key"]
    ):
        raise ValueError("Identity-key event accounting does not reconcile")


def publish_run(
    config, source: Path, expected_rows: int, source_hash: str, source_manifest: dict
) -> dict:
    """Publish one unique identity generation, switching the manifest last."""
    root = config.root
    token = uuid.uuid4().hex
    output = root / "data/interim/identity_resolved" / (token + ".parquet")
    manifest = root / "artifacts/metrics/song_identity.json"
    for path in (output, manifest):
        if path != path.resolve() or path.is_relative_to(config.raw_dir):
            raise ValueError("Unsafe output path")
        path.parent.mkdir(parents=True, exist_ok=True)
    tmp = manifest.with_name("." + token + ".tmp")
    try:
        result = partition(source, output, config, expected_rows)
        validate_run(result, expected_rows)
        if file_hash(source) != source_hash:
            raise ValueError("Cleaned input changed during identity resolution")
        result["output"] = {
            "path": str(output.relative_to(root)),
            "bytes": output.stat().st_size,
            "file_sha256": file_hash(output),
        }
        result.update(
            step="3.3",
            source={
                **result["source"],
                "file_sha256": source_hash,
                "manifest": "artifacts/metrics/data_cleaning.json",
                "manifest_step": source_manifest.get("step"),
                "manifest_created_utc": source_manifest.get("created_utc"),
            },
            configuration_sha256=config.sha256,
            created_utc=datetime.now(UTC).isoformat(),
            policy=config.settings["policy_version"],
            identity_policy={
                "namespaces": list(NAMESPACES),
                "fallback_normalization": "NFC_trim_preserve_case",
                "invalid_or_missing_mbid": "artist_track_tuple_fallback",
                "different_recording_mbids": "keep_distinct",
                "ambiguous_identities": "preserve_and_flag",
                "musicbrainz_search_candidates": "not_assigned",
            },
            schema={
                "name": "identity_resolved",
                "fields": [
                    {"name": field.name, "type": str(field.type), "nullable": field.nullable}
                    for field in IDENTITY
                ],
            },
            pyarrow=pa.__version__,
            implementation_sha256=file_hash(Path(__file__)),
        )
        tmp.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
        os.replace(tmp, manifest)
    except BaseException:
        output.unlink(missing_ok=True)
        raise
    finally:
        tmp.unlink(missing_ok=True)
    return result


def main() -> None:
    config = load_config(ROOT / "configs/preprocessing.yaml", ROOT)
    baseline = config.settings["raw_sha256"]
    if any(file_hash(config.raw_dir / name) != digest for name, digest in baseline.items()):
        raise ValueError("Raw integrity mismatch")
    cleaning_manifest = ROOT / "artifacts/metrics/data_cleaning.json"
    cleaning = json.loads(cleaning_manifest.read_text())
    cleaned = cleaning["outputs"]["cleaned"]
    source = (ROOT / cleaned["path"]).resolve()
    if not source.is_relative_to(ROOT / "data/interim/cleaned") or not source.is_file():
        raise ValueError("Unsafe or missing cleaned identity input")
    expected_rows = cleaning["categories"]["cleaned"]["rows"]
    if file_hash(source) != cleaned["file_sha256"]:
        raise ValueError("Cleaned Parquet integrity mismatch")
    if (
        shutil.disk_usage(ROOT).free
        < config.settings["resources"]["planned_free_disk_gib"] * 2**30
    ):
        raise ValueError("Insufficient free disk")
    result = publish_run(
        config, source, expected_rows, cleaned["file_sha256"], cleaning
    )
    print(
        "Published",
        result["output"]["path"],
        "for",
        result["source"]["rows"],
        "cleaned events",
        flush=True,
    )


if __name__ == "__main__":
    main()
