"""Bounded TSV reading and atomic publication of the foundation report."""

import json
import os
from collections.abc import Iterator
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import BinaryIO

from ml.data_collection.verify_dataset import EVENT_COLUMNS, validate_output_path
from ml.preprocessing.config import Config


def read_chunks(
    stream: BinaryIO, rows: int, max_bytes: int, chunk_bytes: int = 16 * 1024**2
) -> Iterator[list[tuple[int, list[str]]]]:
    """Return one-based physical lines and original values without logging field contents."""
    if rows <= 0 or max_bytes <= 0 or chunk_bytes < max_bytes:
        raise ValueError("Invalid chunk or record limits")
    batch = []
    used = 0
    number = 0
    while raw := stream.readline(max_bytes + 1):
        number += 1
        if len(raw) > max_bytes:
            raise ValueError(f"Line {number} exceeds the byte limit")
        if batch and (len(batch) == rows or used + len(raw) > chunk_bytes):
            yield batch
            batch = []
            used = 0
        try:
            record = raw[:-2] if raw.endswith(b"\r\n") else raw.removesuffix(b"\n")
            fields = record.decode("utf-8").split("\t")
        except UnicodeDecodeError:
            raise ValueError(f"Invalid UTF-8 at line {number}") from None
        if len(fields) != len(EVENT_COLUMNS):
            raise ValueError(f"Unexpected field count at line {number}")
        batch.append((number, fields))
        used += len(raw)
    if batch:
        yield batch


def report_path(config: Config) -> Path:
    path = validate_output_path(config.report, config.raw_dir)
    allowed = config.root / "artifacts/metrics/preprocessing_foundation.json"
    if path != allowed or path == config.fixture:
        raise ValueError("Only the designated foundation report may be replaced")
    return path


def publish(config: Config, report: dict) -> None:
    path = report_path(config)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=".foundation-", delete=False
        ) as handle:
            tmp = Path(handle.name)
            json.dump(report, handle, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
