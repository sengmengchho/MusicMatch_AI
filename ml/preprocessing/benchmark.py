"""Bounded synthetic reader benchmark for the approved WSL environment."""

import hashlib
import platform
import resource
import time
from importlib.metadata import version
from tempfile import TemporaryFile

import pyarrow as pa

from ml.preprocessing.config import Config
from ml.preprocessing.io import read_chunks
from ml.preprocessing.schemas import RAW, validate_table


def measure(stream, chunk_rows, max_bytes, chunk_bytes=16 * 1024**2):
    start = time.perf_counter()
    digest = hashlib.sha256()
    count = batches = logical_bytes = 0
    for batch in read_chunks(stream, chunk_rows, max_bytes, chunk_bytes):
        columns = list(zip(*(fields for _, fields in batch), strict=True))
        table = pa.Table.from_arrays(
            [pa.array(col, type=pa.string()) for col in columns], schema=RAW
        )
        validate_table("raw", table)
        for _, fields in batch:
            digest.update(("\t".join(fields) + "\n").encode())
        logical_bytes += table.nbytes
        count += len(batch)
        batches += 1
        del table, columns, batch
    elapsed = time.perf_counter() - start
    return {
        "rows": count,
        "chunks": batches,
        "canonical_sha256": digest.hexdigest(),
        "arrow_logical_bytes": logical_bytes,
        "seconds": elapsed,
        "rows_per_second": count / elapsed,
    }


def benchmark(config: Config) -> dict:
    settings = config.settings
    limits = settings["resources"]
    # Cap the seed input before loading it. All expanded rows live in a temporary file.
    with config.fixture.open("rb") as handle:
        source = handle.read(65537)
    if not source or len(source) > 65536 or not source.endswith(b"\n"):
        raise ValueError("Fixture must be a nonempty LF-terminated TSV of at most 64 KiB")
    lines = source.split(b"\n")[:-1]
    cycles, remainder = divmod(limits["benchmark_rows"], len(lines))
    tail = b"".join(line + b"\n" for line in lines[:remainder])
    size = cycles * len(source) + len(tail)
    if size > 128 * 1024**2:
        raise ValueError("Expanded fixture exceeds the 128 MiB temporary-file limit")
    with TemporaryFile() as stream:
        for _ in range(cycles):
            stream.write(source)
        stream.write(tail)
        stream.seek(0)
        first = measure(
            stream, limits["chunk_rows"], limits["max_record_bytes"], limits["chunk_bytes"]
        )
        stream.seek(0)
        replay = measure(
            stream, limits["chunk_rows"], limits["max_record_bytes"], limits["chunk_bytes"]
        )
    stable = ("rows", "chunks", "canonical_sha256", "arrow_logical_bytes")
    if first["rows"] != limits["benchmark_rows"] or any(first[k] != replay[k] for k in stable):
        raise ValueError("Deterministic replay failed")
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    if peak > limits["target_rss_mib"]:
        raise ValueError("Process high-water RSS exceeded the configured target")
    return {
        "step": "3.1",
        "mode": "synthetic",
        "python": platform.python_version(),
        "libraries": {"pyarrow": pa.__version__, "PyYAML": version("PyYAML")},
        "configuration_sha256": config.sha256,
        "configuration": settings,
        "fixture_sha256": hashlib.sha256(source).hexdigest(),
        "fixture_rows": len(lines),
        "temporary_input_bytes": size,
        "first_pass": first,
        "second_pass": replay,
        "process_peak_rss_mib": peak,
        "replay_matches": True,
        "estimated_raw_arrow_gib_at_19150868_rows": first["arrow_logical_bytes"]
        / first["rows"]
        * 19_150_868
        / 1024**3,
    }
