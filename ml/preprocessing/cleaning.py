"""Step 3.2: publish validated, lossless event partitions via one atomic manifest."""

import hashlib
import json
import os
import resource
import shutil
import tempfile
import time
import uuid
from contextlib import ExitStack
from datetime import UTC, datetime
from itertools import islice
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from ml.data_collection.audit_dataset import CONTROL_PATTERN, POSSIBLE_MOJIBAKE_MARKERS
from ml.data_collection.verify_dataset import EVENT_FILENAME
from ml.preprocessing.config import load_config
from ml.preprocessing.io import read_chunks
from ml.preprocessing.pipeline import ROOT
from ml.preprocessing.schemas import CLEANED, QUARANTINED, validate_table

CATEGORIES = ("cleaned", "quarantine", "redundant")
EXPECTED = dict(cleaned=19_150_865, quarantine=2, redundant=1)
FLAGS = (
    "missing_artist_mbid",
    "missing_track_mbid",
    "artist_name_multiple_ids",
    "artist_id_multiple_names",
    "track_name_pair_multiple_ids",
    "possible_mojibake",
    "replacement_character",
    "control_character",
)


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def batches(path, limits):
    with path.open("rb") as stream:
        yield from read_chunks(
            stream, limits["chunk_rows"], limits["max_record_bytes"], limits["chunk_bytes"]
        )


def conflict_sets(path, limits):
    """Count contradictory raw labels in a first pass, with no catalog merges."""
    seen = [{}, {}, {}]
    conflicts = [set(), set(), set()]
    for batch in batches(path, limits):
        for _, (_, _, aid, artist, tid, title) in batch:
            for i, key, value in ((0, artist, aid), (1, aid, artist), (2, (artist, title), tid)):
                if key and value and seen[i].setdefault(key, value) != value:
                    conflicts[i].add(key)
        if rss() > limits["target_rss_mib"]:
            raise ValueError("Memory limit reached during conflict scan")
    return conflicts


def quality(fields, conflicts):
    _, _, aid, artist, tid, title = fields
    flags = []
    if not aid:
        flags.append(FLAGS[0])
    if not tid:
        flags.append(FLAGS[1])
    if artist in conflicts[0]:
        flags.append(FLAGS[2])
    if aid in conflicts[1]:
        flags.append(FLAGS[3])
    if (artist, title) in conflicts[2]:
        flags.append(FLAGS[4])
    text = "\t".join(fields)
    if any(marker in text for marker in POSSIBLE_MOJIBAKE_MARKERS):
        flags.append(FLAGS[5])
    if "\ufffd" in text:
        flags.append(FLAGS[6])
    if CONTROL_PATTERN.search(text):
        flags.append(FLAGS[7])
    return flags


def record_stats():
    return {
        "rows": 0,
        "min_utc": None,
        "max_utc": None,
        "late_may_june_2009": 0,
        "flags": dict.fromkeys(FLAGS, 0),
    }


def observe(stats, ts, flags):
    stats["rows"] += 1
    if stats["min_utc"] is None or ts < stats["min_utc"]:
        stats["min_utc"] = ts
    if stats["max_utc"] is None or ts > stats["max_utc"]:
        stats["max_utc"] = ts
    if "2009-05-06" <= ts < "2009-07":
        stats["late_may_june_2009"] += 1
    for flag in flags:
        stats["flags"][flag] += 1


def logical_update(digest, table):
    """Hash rows in physical order, using TSV framing and the fixed typed schema."""
    cols = []
    for col in table.itercolumns():
        if pa.types.is_list(col.type):
            col = pc.binary_join(col, ",")
        if pa.types.is_timestamp(col.type):
            col = pc.cast(col, pa.timestamp("s", tz="UTC"))
            col = pc.cast(col, pa.int64())
        cols.append(pc.fill_null(pc.cast(col, pa.string()), ""))
    joined = pc.binary_join_element_wise(*cols, "\t")
    lines = pc.binary_join_element_wise(joined, "\n", "")
    for chunk in lines.chunks:
        digest.update(chunk.buffers()[2])


def output_table(records, source_hash, policy, category):
    numbers, fields, flags, reasons, survivors = zip(*records)
    columns = [pa.array(col, type=pa.string()) for col in zip(*fields)]
    n = len(records)
    columns.extend(
        [
            pa.repeat(pa.scalar(source_hash), n),
            pa.array(numbers),
            pa.repeat(pa.scalar(policy), n),
            pa.array(flags, type=pa.list_(pa.string())),
        ]
    )
    if category == "cleaned":
        columns.append(pc.strptime(columns[1], format="%Y-%m-%dT%H:%M:%SZ", unit="s"))
        schema = CLEANED
    else:
        columns.extend([pa.array(reasons), pa.array(survivors, type=pa.int64())])
        schema = QUARANTINED
    table = pa.Table.from_arrays(columns, schema=schema)
    validate_table("cleaned" if category == "cleaned" else "quarantined", table)
    return table


def partition(path, paths, config, source_hash, pairs):
    start = time.monotonic()
    limits = config.settings["resources"]
    conflicts = conflict_sets(path, limits)
    source_stats = record_stats()
    stats = {name: record_stats() for name in CATEGORIES}
    digests = {name: hashlib.sha256() for name in CATEGORIES}
    survivors = {first: None for first in pairs.values()}
    verified = set()
    with ExitStack() as stack:
        writers = {
            k: stack.enter_context(
                pq.ParquetWriter(
                    p,
                    CLEANED if k == "cleaned" else QUARANTINED,
                    compression="zstd",
                    write_page_checksum=True,
                )
            )
            for k, p in paths.items()
        }
        for batch in batches(path, limits):
            groups = {key: [] for key in CATEGORIES}
            for line, fields in batch:
                ts = fields[1]
                flags = quality(fields, conflicts)
                reason = survivor = None
                category = "cleaned"
                if line in survivors:
                    survivors[line] = "\t".join(fields).encode()
                if line in pairs:
                    survivor = pairs[line]
                    if survivors[survivor] != "\t".join(fields).encode():
                        raise ValueError("Audited duplicate failed original-byte comparison")
                    category, reason = "redundant", "byte_identical_copy"
                    verified.add(line)
                elif ts[:4] in {"2010", "2013"}:
                    category, reason = "quarantine", "isolated_late_timestamp"
                observe(source_stats, ts, flags)
                observe(stats[category], ts, flags)
                groups[category].append((line, fields, flags, reason, survivor))
            for key, records in groups.items():
                if records:
                    table = output_table(
                        records, source_hash, config.settings["policy_version"], key
                    )
                    logical_update(digests[key], table)
                    writers[key].write_table(table)
            if rss() > limits["target_rss_mib"]:
                raise ValueError("Memory limit reached during cleaning")
    if verified != set(pairs):
        raise ValueError("Audited duplicate lines missing from source")
    for key, p in paths.items():
        reader = pq.ParquetFile(p, page_checksum_verification=True)
        expected_schema = CLEANED if key == "cleaned" else QUARANTINED
        # Parquet stores second-resolution timestamps as milliseconds. Cast back losslessly.
        if reader.schema_arrow.names != expected_schema.names:
            raise ValueError("Unexpected Parquet columns")
        actual = hashlib.sha256()
        count = 0
        for batch in reader.iter_batches(batch_size=min(limits["chunk_rows"], 32768)):
            table = pa.Table.from_batches([batch]).cast(expected_schema, safe=True)
            validate_table("cleaned" if key == "cleaned" else "quarantined", table)
            logical_update(actual, table)
            count += len(table)
        if count != stats[key]["rows"] or actual.digest() != digests[key].digest():
            raise ValueError("Parquet readback differs from classified source")
    elapsed = time.monotonic() - start
    return {
        "source": source_stats,
        "categories": stats,
        "conflict_groups": list(map(len, conflicts)),
        "verified_duplicates": len(verified),
        "text_repairs": 0,
        "outputs": {
            k: {
                "bytes": p.stat().st_size,
                "logical_sha256": digests[k].hexdigest(),
                "file_sha256": file_hash(p),
            }
            for k, p in paths.items()
        },
        "seconds": elapsed,
        "rows_per_second": source_stats["rows"] / elapsed,
        "peak_rss_mib": rss(),
    }


def validate_run(result, expected):
    counts = {k: v["rows"] for k, v in result["categories"].items()}
    if counts != expected or sum(counts.values()) != result["source"]["rows"]:
        raise ValueError(f"Unexpected dispositions; approval required: {counts}")


def publish_run(config, source, source_hash, pairs, expected, benchmark, audit):
    """Publish unique Parquet generations first; switch one manifest only after validation."""
    root = config.root
    token = uuid.uuid4().hex
    paths = {k: root / "data/interim" / k / (token + ".parquet") for k in CATEGORIES}
    manifest = root / "artifacts/metrics/data_cleaning.json"
    for path in [*paths.values(), manifest]:
        if path != path.resolve() or path.is_relative_to(config.raw_dir):
            raise ValueError("Unsafe output path")
        path.parent.mkdir(parents=True, exist_ok=True)
    tmp = manifest.with_name("." + token + ".tmp")
    try:
        result = partition(source, paths, config, source_hash, pairs)
        validate_run(result, expected)
        if audit:
            observed = result["source"]
            flags = observed["flags"]
            if (
                result["conflict_groups"] != [2295, 131, 4517]
                or [flags[k] for k in (FLAGS[0], FLAGS[1], FLAGS[5], FLAGS[6], FLAGS[7])]
                != [602166, 2168588, 3693, 80, 1526]
                or observed["late_may_june_2009"] != 153471
            ):
                raise ValueError("Full quality counts disagree with Phase 2; approval required")
        if file_hash(source) != source_hash:
            raise ValueError("Source changed during processing")
        for k, path in paths.items():
            result["outputs"][k]["path"] = str(path.relative_to(root))
        result.update(
            step="3.2",
            source_sha256=source_hash,
            configuration_sha256=config.sha256,
            created_utc=datetime.now(UTC).isoformat(),
            benchmark=benchmark,
            policy=config.settings["policy_version"],
            pyarrow=pa.__version__,
            implementation_sha256=file_hash(Path(__file__)),
        )
        tmp.write_text(json.dumps(result, indent=2) + "\n")
        os.replace(tmp, manifest)
    except BaseException:
        for path in paths.values():
            path.unlink(missing_ok=True)
        raise
    finally:
        tmp.unlink(missing_ok=True)
    return result


def main():
    config = load_config(ROOT / "configs/preprocessing.yaml", ROOT)
    source = config.raw_dir / EVENT_FILENAME
    baseline = config.settings["raw_sha256"]
    if any(file_hash(config.raw_dir / name) != digest for name, digest in baseline.items()):
        raise ValueError("Raw integrity mismatch")
    if shutil.disk_usage(ROOT).free < config.settings["resources"]["planned_free_disk_gib"] * 2**30:
        raise ValueError("Insufficient free disk")
    audit = json.loads((ROOT / "artifacts/metrics/dataset_quality_audit.json").read_text())
    groups = audit["metrics"]["duplicates"]["confirmation"]["record_groups"]
    pairs = {line: g["lines"][0] for g in groups if g["byte_identical"] for line in g["lines"][1:]}
    if len(pairs) != 1:
        raise ValueError("Expected one audited redundant copy")
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        sample = base / "sample.tsv"
        with source.open("rb") as inp, sample.open("wb") as out:
            for frac in (0, 0.5, 0.95):
                inp.seek(int(source.stat().st_size * frac))
                if frac:
                    inp.readline()
                out.writelines(islice(inp, 10000))
        perf = partition(
            sample, {k: base / (k + ".parquet") for k in CATEGORIES}, config, file_hash(sample), {}
        )
        benchmark = {k: perf[k] for k in ("seconds", "rows_per_second", "peak_rss_mib")}
        benchmark["rows"] = perf["source"]["rows"]
        print("Real-data preflight benchmark:", benchmark, flush=True)
    result = publish_run(config, source, baseline[EVENT_FILENAME], pairs, EXPECTED, benchmark, True)
    print("Validated and published", result["source"]["rows"], "source events", flush=True)


if __name__ == "__main__":
    main()
