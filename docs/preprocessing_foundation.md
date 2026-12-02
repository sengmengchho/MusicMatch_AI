# Step 3.1 · Preprocessing foundation

**Approved, 1 December 2026.** The owner approved Phase 2 and its dataset, identity, metadata and evaluation policies, and approved this foundation step. Step 3.1 implements a synthetic reader benchmark and the contracts that later stages use. Its only persistent run output is the private JSON manifest.

## Run and inspect

From the repository root, in the approved WSL environment:

```bash
source /home/meng/.venvs/musicmatch-ai-linux/bin/activate
python -m ml.preprocessing.pipeline
python -m pytest tests/unit/test_preprocessing_foundation.py -q
python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=musicmatch-ai-linux notebooks/04_preprocessing_foundation.ipynb
```

The configuration pins seed 42 for subsequent randomized work. This benchmark repeats the checked-in fixture in physical order and requires no random draws. Rerun from the beginning after interruption. A temporary file in the destination directory is flushed and atomically replaces the previous complete report after both passes agree. Failed validation preserves the last report. Concurrent successful runs each publish a complete manifest; the last replacement wins.

## How the components fit

| Component | Responsibility |
| --- | --- |
| [Configuration](../configs/preprocessing.yaml) and [loader](../ml/preprocessing/config.py) | Versioned policy, schema names and original field order, source paths and three SHA-256 baselines, training support of one, global UTC 80/10/10 split, supplementary cached metadata, worker and memory budgets. |
| [Schema contracts](../ml/preprocessing/schemas.py) | Raw uses six original non-null strings, including blanks. Cleaned adds source hash, one-based physical line, rule version, quality flags and UTC timestamp. Quarantined adds lineage, reason and optional survivor line. Identity-resolved adds the typed key components. Processed adds partition and nullable train indices for cold cases. |
| [Reader and publisher](../ml/preprocessing/io.py) | Detect invalid UTF-8, unexpected column counts and oversized lines, reporting the line number. Bound each batch by rows and encoded bytes. Keep field values and line order unchanged. Resolve report paths before opening inputs and allow only the dedicated metrics file. |
| [Benchmark](../ml/preprocessing/benchmark.py) and [entry point](../ml/preprocessing/pipeline.py) | Expand only the synthetic fixture, validate two streaming passes against the raw Arrow schema, and publish timing, memory, storage, versions, configuration, implementation hashes and deterministic digests. |
| [Fixture](../tests/fixtures/preprocessing/events.tsv) and [tests](../tests/unit/test_preprocessing_foundation.py) | Thirteen fictional six-field events and 21 deterministic test cases. Lines 1–3 cover a byte duplicate and conflicting recording IDs. Line 4 is a later replay. Lines 5–7 cover missing IDs, a mojibake marker and a control character. Lines 8–9 share a timestamp. Line 11 introduces a new listener and item, and lines 12–13 are isolated late events. |

Future transformations use the approved contracts in the [preprocessing policy](preprocessing_policy.md). Schema validation today checks columns, types, order, nullability and required values. Semantic rules such as assigning identity namespaces or deciding quarantine membership belong to the later gated steps. Physical lines with invalid UTF-8 or field counts currently stop the run before publication.

## Measured synthetic benchmark

| Measure | Observed in WSL Python 3.14.4 |
| --- | ---: |
| Rows / chunks per pass | 200,000 / 2 |
| Synthetic temporary input | 15,569,299 bytes |
| First pass | 1.657 s · 120,699 rows/s |
| Replay | 0.733 s · 272,827 rows/s |
| Peak resident memory for the process | 196.22 MiB |
| Logical raw Arrow payload, one pass | 19,169,299 bytes · 95.85 bytes/row |
| Extrapolation to 19,150,868 rows at this width | 1.71 GiB |

Both passes produced SHA-256 `d524e4b1da073576a66b5916e4dd9e060a85e4fa1936911820b6670bc1f928a1` over tab-joined original fields with LF record endings. The fixture's file-byte fingerprint is recorded separately. The notebook independently recomputes the output digest and storage estimate, and compares one-row and four-row chunks.

Throughput includes decoding, Arrow conversion, schema validation and hashing. The clock excludes fixture expansion and final report writing. The first pass includes first-use library work; the replay benefits from warmed libraries and filesystem cache. Peak RSS is the WSL process high-water mark. The memory target is checked after the passes. Row, byte, line and scratch limits independently bound the experiment. The 20 GiB free-disk figure is a planning budget for later production work.

The extrapolation covers the six uncompressed logical Arrow columns at synthetic string lengths. It excludes future lineage, intermediates and Parquet compression. Repeating 13 records exercises full-size batches but does not reproduce the real catalog's variety or I/O characteristics. Only integrity checks read the complete raw input.

## Verification and gate

The 130-test preflight passed. After implementation, all 151 tests passed, including 21 foundation cases. Ruff, pip dependency consistency, environment imports and Git whitespace checks passed. The five notebook code cells executed in a fresh WSL kernel and ended with `AGREEMENT: PASS`. Jupyter emitted a kernel TCP transport warning. Git emitted line-ending conversion notices on existing tracked files.

All three original raw SHA-256 values matched the [inventory](dataset_inventory.md). Private datasets, cache, credentials and generated metrics remain ignored. The owner approved Step 3.1 and later Step 3.2; cleaning is [completed and validated](data_cleaning_report.md). The separately authorized [Step 3.3 identity resolution](song_identity_report.md) is completed and validated and awaits owner approval; the full suite has grown from 151 to 163 tests. Step 3.4 is not authorized.
