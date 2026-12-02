"""Reusable, bounded exploration helpers for the Last.fm 1K dataset.

This module supports Step 2.4 exploratory data understanding only. It never
modifies the raw dataset and never persists a sampled dataset. The single
bounded-memory pass selects physical record positions with a seeded random
generator, keeps only the selected records, and reports strict decoding or
field-count failures without substituting rejected records.

Sample fingerprint definition
-----------------------------
The fingerprint is the SHA-256 digest of the following byte stream, in
ascending selected-position order:

* an unsigned big-endian 64-bit position index for each selected record, and
* the selected record's original bytes with trailing ``\\r``/``\\n`` removed.

It identifies the exact selected sample for reproducibility checks. It is not a
replacement for the full-file integrity checksum recorded in Step 2.3.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import struct
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np
import pandas as pd

from ml.data_collection.verify_dataset import (
    EVENT_COLUMNS,
    EVENT_FILENAME,
    PUBLISHER_EVENT_LINES,
    REQUIRED_FILES,
    validate_output_path,
)

SCRIPT_VERSION = "1.0.0"
RANDOM_SEED = 42
SAMPLE_SIZE = 100_000
VERIFIED_TOTAL_RECORDS = PUBLISHER_EVENT_LINES
DEFAULT_DATA_DIR = Path("data/raw/lastfm-dataset-1K")
DEFAULT_REPORT_PATH = Path("artifacts/metrics/dataset_exploration.json")

# A unit separator is used so that ("A B", "C") and ("A", "B C") stay distinct.
ITEM_KEY_SEPARATOR = "\u0001"

POSSIBLE_MOJIBAKE_MARKERS = ("\ufffd", "Ã", "Â", "â€")

ProgressCallback = Callable[[int, int], None]


class ExplorationError(ValueError):
    """Raised for invalid exploration configuration or unsafe output paths."""


class SampleSizeError(ExplorationError):
    """Raised when a requested sample size is not usable."""


class TotalRecordCountError(ExplorationError):
    """Raised when the observed source record count differs from the verified one."""


class SourceChangedError(ExplorationError):
    """Raised when the source file changes while it is being sampled."""


@dataclass(frozen=True)
class SampleResult:
    """Bounded sample produced by one streaming pass over the event file.

    ``records`` holds only analyzable six-field records. Rejected records are
    reported separately and are never replaced by other sampled positions.
    """

    requested_sample_size: int
    selected_positions: tuple[int, ...]
    expected_total_records: int | None
    observed_total_records: int
    records: list[tuple[str, ...]]
    decode_failures: list[dict[str, Any]]
    malformed_records: list[dict[str, Any]]
    fingerprint: str
    elapsed_seconds: float
    source_size_before: int
    source_size_after: int
    source_modified: bool


def make_sampling_plan(
    total_records: int,
    sample_size: int = SAMPLE_SIZE,
    seed: int = RANDOM_SEED,
) -> tuple[int, ...]:
    """Return sorted zero-based positions selected uniformly without replacement."""
    if total_records <= 0:
        raise SampleSizeError("total_records must be positive")
    if sample_size <= 0:
        raise SampleSizeError("sample_size must be a positive integer")
    if sample_size > total_records:
        raise SampleSizeError(
            f"sample_size {sample_size:,} exceeds available records {total_records:,}"
        )
    rng = random.Random(seed)
    return tuple(sorted(rng.sample(range(total_records), sample_size)))


def stream_sample(
    path: Path,
    plan: Sequence[int],
    expected_total_records: int | None = None,
    progress_callback: ProgressCallback | None = None,
) -> SampleResult:
    """Read the event file once, retaining only the planned record positions."""
    positions = tuple(int(position) for position in plan)
    if any(position < 0 for position in positions):
        raise ExplorationError("sample positions must be non-negative")
    if len(set(positions)) != len(positions):
        raise ExplorationError("sample positions must be unique")
    if list(positions) != sorted(positions):
        raise ExplorationError("sample positions must be in ascending order")

    selected = set(positions)
    digest = hashlib.sha256()
    records: list[tuple[str, ...]] = []
    decode_failures: list[dict[str, Any]] = []
    malformed_records: list[dict[str, Any]] = []
    expected_fields = len(EVENT_COLUMNS)

    before = path.stat()
    started = time.perf_counter()
    index = -1
    with path.open("rb") as handle:
        for index, raw_line in enumerate(handle):
            if index in selected:
                raw_record = raw_line.rstrip(b"\r\n")
                digest.update(struct.pack(">Q", index))
                digest.update(raw_record)
                try:
                    text = raw_record.decode("utf-8")
                except UnicodeDecodeError as exc:
                    decode_failures.append(
                        {
                            "position": index,
                            "reason": exc.reason,
                            "error": f"strict UTF-8 decode failed at byte {exc.start}",
                        }
                    )
                else:
                    fields = tuple(text.split("\t"))
                    if len(fields) != expected_fields:
                        malformed_records.append(
                            {"position": index, "field_count": len(fields)}
                        )
                    else:
                        records.append(fields)

            if progress_callback is not None and index % 1_000_000 == 0:
                progress_callback(index + 1, expected_total_records or 0)

    observed_total_records = index + 1
    after = path.stat()
    elapsed = time.perf_counter() - started

    if progress_callback is not None:
        progress_callback(observed_total_records, expected_total_records or observed_total_records)

    source_modified = (
        before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns
    )
    if source_modified:
        raise SourceChangedError("event file changed while it was being sampled")
    if expected_total_records is not None and observed_total_records != expected_total_records:
        raise TotalRecordCountError(
            f"expected {expected_total_records:,} records, observed {observed_total_records:,}"
        )

    return SampleResult(
        requested_sample_size=len(positions),
        selected_positions=positions,
        expected_total_records=expected_total_records,
        observed_total_records=observed_total_records,
        records=records,
        decode_failures=decode_failures,
        malformed_records=malformed_records,
        fingerprint=digest.hexdigest(),
        elapsed_seconds=elapsed,
        source_size_before=before.st_size,
        source_size_after=after.st_size,
        source_modified=source_modified,
    )


def build_sample_dataframe(records: Sequence[Sequence[str]]) -> pd.DataFrame:
    """Build a string-typed exploratory DataFrame that preserves empty fields."""
    frame = pd.DataFrame(list(records), columns=list(EVENT_COLUMNS))
    for column in frame.columns:
        frame[column] = frame[column].astype("string")
    return frame


def is_missing_series(series: pd.Series) -> pd.Series:
    """Return True where a value is null or blank after trimming whitespace."""
    text = series.astype("string")
    return series.isna() | text.fillna("").str.strip().eq("")


def missing_value_table(frame: pd.DataFrame) -> list[dict[str, Any]]:
    """Summarize null, blank and combined missing counts for every column."""
    total = int(len(frame))
    rows: list[dict[str, Any]] = []
    for column in frame.columns:
        series = frame[column]
        null_count = int(series.isna().sum())
        non_null_text = series.astype("string").fillna("")
        blank_count = int((series.notna() & non_null_text.str.strip().eq("")).sum())
        missing_count = int((series.isna() | non_null_text.str.strip().eq("")).sum())
        rows.append(
            {
                "column": str(column),
                "analyzed_records": total,
                "null_count": null_count,
                "blank_count": blank_count,
                "missing_count": missing_count,
                "nonmissing_count": total - missing_count,
                "missing_rate_percent": (100.0 * missing_count / total) if total else None,
            }
        )
    return rows


def user_activity_stats(frame: pd.DataFrame, user_column: str = "user_id") -> dict[str, Any]:
    """Describe sampled events per observed user without exposing identifiers."""
    counts = frame[user_column].value_counts()
    values = counts.astype("float64")
    if values.empty:
        return {
            "observed_users": 0,
            "events_analyzed": 0,
            "mean": None,
            "median": None,
            "min": None,
            "max": None,
            "std": None,
            "p25": None,
            "p50": None,
            "p75": None,
            "p90": None,
            "p95": None,
            "p99": None,
        }
    quantiles = values.quantile([0.25, 0.5, 0.75, 0.9, 0.95, 0.99])
    return {
        "observed_users": int(counts.size),
        "events_analyzed": int(counts.sum()),
        "mean": float(values.mean()),
        "median": float(values.median()),
        "min": int(values.min()),
        "max": int(values.max()),
        "std": float(values.std(ddof=1)) if counts.size > 1 else None,
        "p25": float(quantiles.loc[0.25]),
        "p50": float(quantiles.loc[0.5]),
        "p75": float(quantiles.loc[0.75]),
        "p90": float(quantiles.loc[0.9]),
        "p95": float(quantiles.loc[0.95]),
        "p99": float(quantiles.loc[0.99]),
    }


def provisional_item_key(artist_name: str | None, track_name: str | None) -> str | None:
    """Return an exploratory (artist, track) key, or None when either field is blank."""
    if artist_name is None or track_name is None:
        return None
    artist = str(artist_name).strip()
    track = str(track_name).strip()
    if not artist or not track:
        return None
    return f"{artist}{ITEM_KEY_SEPARATOR}{track}"


def make_provisional_items(frame: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Add an exploratory item key and report records excluded for blank names."""
    artist_missing = is_missing_series(frame["artist_name"])
    track_missing = is_missing_series(frame["track_name"])
    excluded_mask = artist_missing | track_missing
    eligible = frame.loc[~excluded_mask].copy()
    eligible["item_key"] = (
        eligible["artist_name"].astype("string")
        + ITEM_KEY_SEPARATOR
        + eligible["track_name"].astype("string")
    )
    return eligible, int(excluded_mask.sum())


def value_counts_summary(
    frame: pd.DataFrame, column: str, top_n: int = 10
) -> dict[str, Any]:
    """Summarize exact nonblank value frequencies without exposing the labels."""
    mask = ~is_missing_series(frame[column])
    counts = frame.loc[mask, column].astype("string").value_counts()
    total = int(counts.sum())
    top_counts = [int(value) for value in counts.head(top_n).to_numpy()]
    top_total = int(sum(top_counts))
    return {
        "column": column,
        "distinct_values": int(counts.size),
        "events_covered": total,
        "top_n": top_n,
        "top_counts": top_counts,
        "top_share_percent": [
            (100.0 * value / total) if total else None for value in top_counts
        ],
        "top_n_coverage_percent": (100.0 * top_total / total) if total else None,
    }


def cumulative_coverage(
    frequencies: pd.Series,
    fractions: Sequence[float] = (0.01, 0.05, 0.10, 0.20),
) -> dict[str, Any]:
    """Compute top-k interaction coverage over ranked provisional items."""
    counts = frequencies.dropna()
    items = int(counts.size)
    total = float(counts.sum())
    points: list[dict[str, Any]] = []
    if items and total > 0:
        ranked = counts.sort_values(ascending=False).to_numpy(dtype="float64")
        cumulative = np.cumsum(ranked)
        for fraction in fractions:
            k = max(1, math.ceil(fraction * items))
            points.append(
                {
                    "fraction": float(fraction),
                    "k": k,
                    "coverage_percent": float(100.0 * cumulative[k - 1] / total),
                }
            )
    return {
        "items": items,
        "total_events": int(total),
        "points": points,
    }


def coverage_curve(frequencies: pd.Series) -> dict[str, Any]:
    """Return rank and cumulative-percentage arrays for a coverage plot."""
    counts = frequencies.dropna()
    if counts.empty:
        return {"ranks": [], "cumulative_percent": [], "items": 0, "total_events": 0}
    ranked = counts.sort_values(ascending=False).to_numpy(dtype="float64")
    cumulative = np.cumsum(ranked)
    total = float(cumulative[-1])
    percentages = (100.0 * cumulative / total) if total > 0 else np.zeros_like(cumulative)
    return {
        "ranks": list(range(1, len(ranked) + 1)),
        "cumulative_percent": [float(value) for value in percentages],
        "items": int(len(ranked)),
        "total_events": int(total),
    }


def matrix_stats(eligible: pd.DataFrame, item_column: str = "item_key") -> dict[str, Any]:
    """Describe the exploratory user-item matrix from distinct observed pairs."""
    if item_column not in eligible.columns:
        raise ExplorationError(f"missing item column: {item_column}")
    events = int(len(eligible))
    users = int(eligible["user_id"].nunique())
    items = int(eligible[item_column].nunique())
    pairs = int(eligible[["user_id", item_column]].drop_duplicates().shape[0])
    possible = users * items
    density = (pairs / possible) if possible > 0 else None
    sparsity = (1.0 - density) if density is not None else None
    return {
        "eligible_interaction_events": events,
        "eligible_users": users,
        "eligible_items": items,
        "distinct_observed_pairs": pairs,
        "matrix_rows": users,
        "matrix_columns": items,
        "possible_pairs": possible,
        "density": density,
        "sparsity": sparsity,
        "pairs_leq_events": pairs <= events,
        "pairs_leq_possible": pairs <= possible,
    }


def parse_utc_timestamps(series: pd.Series) -> tuple[pd.Series, int]:
    """Parse timestamps as UTC and count null/invalid results."""
    parsed = pd.to_datetime(series.astype("string"), utc=True, errors="coerce")
    return parsed, int(parsed.isna().sum())


def count_text_anomalies(series: pd.Series) -> int:
    """Count sampled values containing common mojibake markers."""
    text = series.astype("string").fillna("")
    pattern = "|".join(re.escape(marker) for marker in POSSIBLE_MOJIBAKE_MARKERS)
    anomaly = text.str.contains(pattern, regex=True)
    return int(anomaly.fillna(False).sum())


def sample_summary(result: SampleResult) -> dict[str, Any]:
    """Return JSON-ready sampling metadata and accounting values."""
    excluded = len(result.decode_failures) + len(result.malformed_records)
    return {
        "requested_sample_size": int(result.requested_sample_size),
        "selected_records": int(len(result.selected_positions)),
        "analyzable_records": int(len(result.records)),
        "decode_failures": int(len(result.decode_failures)),
        "malformed_records": int(len(result.malformed_records)),
        "excluded_records": int(excluded),
        "accounting_invariant": len(result.records) + excluded
        == len(result.selected_positions),
        "expected_total_records": result.expected_total_records,
        "observed_total_records": int(result.observed_total_records),
        "fingerprint": result.fingerprint,
        "elapsed_seconds": round(float(result.elapsed_seconds), 3),
        "source_size_before": int(result.source_size_before),
        "source_size_after": int(result.source_size_after),
        "source_unchanged": not result.source_modified,
        "decode_failure_details": result.decode_failures,
        "malformed_record_details": result.malformed_records,
    }


def to_jsonable(value: Any) -> Any:
    """Convert pandas/NumPy values to JSON-compatible finite Python values."""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): to_jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    if value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        number = float(value)
        return number if math.isfinite(number) else None
    if isinstance(value, np.bool_):
        return bool(value)
    raise TypeError(f"value of type {type(value).__name__} is not JSON-compatible")


def write_exploration_report(
    report: dict[str, Any],
    output_path: Path,
    data_dir: Path,
) -> Path:
    """Validate the destination and write a JSON report outside the raw dataset."""
    safe_output = validate_output_path(output_path, data_dir)
    safe_output.parent.mkdir(parents=True, exist_ok=True)
    safe_output.write_text(
        json.dumps(to_jsonable(report), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return safe_output


def validate_figure_path(path: Path, data_dir: Path) -> Path:
    """Reject figure destinations inside the raw dataset or named like raw files."""
    output = path.expanduser().resolve()
    data = data_dir.expanduser().resolve()
    if output == data or data in output.parents:
        raise ExplorationError("figure output must not be inside the raw dataset directory")
    for name in REQUIRED_FILES:
        if output == (data / name).resolve():
            raise ExplorationError("figure output must not overwrite a raw dataset file")
    if output.suffix.lower() != ".png":
        raise ExplorationError("figure output must end in .png")
    return output


def save_figure(fig: Any, path: Path, data_dir: Path) -> Path:
    """Save a matplotlib figure to a validated ignored artifact location."""
    safe_path = validate_figure_path(path, data_dir)
    safe_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(safe_path, dpi=150, bbox_inches="tight")
    return safe_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Sample the Last.fm 1K events file reproducibly without modifying it."
    )
    default_root = Path(__file__).resolve().parents[2]
    parser.add_argument("--project-root", type=Path, default=default_root)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--sample-size", type=int, default=SAMPLE_SIZE)
    parser.add_argument("--seed", type=int, default=RANDOM_SEED)
    parser.add_argument(
        "--expected-total-records", type=int, default=VERIFIED_TOTAL_RECORDS
    )
    parser.add_argument("--output", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    project_root = args.project_root.expanduser().resolve()
    data_dir = args.data_dir.expanduser()
    if not data_dir.is_absolute():
        data_dir = project_root / data_dir

    try:
        plan = make_sampling_plan(
            args.expected_total_records, args.sample_size, args.seed
        )
        result = stream_sample(
            data_dir / EVENT_FILENAME, plan, args.expected_total_records
        )
    except (ExplorationError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    summary = sample_summary(result)
    summary["seed"] = args.seed
    print(f"MusicMatch AI dataset exploration sampler v{SCRIPT_VERSION}")
    print(json.dumps(to_jsonable(summary), indent=2))
    if args.output is not None:
        write_exploration_report(summary, args.output, data_dir)
        print(f"[INFO] report: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
