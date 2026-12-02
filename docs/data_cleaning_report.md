# Step 3.2 · Data cleaning and quality handling

**2 December 2026 · Step 3.2 approved.** Step 3.1 is approved. Cleaning accounted for all 19,150,868 original listening events. The retained events were consumed by the separately authorized [Step 3.3 identity run](song_identity_report.md), which is approved; [Step 3.4 chronological splitting](chronological_splitting_report.md) is completed and validated and awaits owner approval. Last.fm events and MusicBrainz metadata remain separate.

## Results

| Disposition | Rows | Compressed bytes | Extra fields beyond the original six and provenance |
| --- | --- | --- | --- |
| cleaned | 19,150,865 | 534,946,708 | UTC timestamp |
| quarantine | 2 | 7,604 | Reason and nullable survivor line |
| redundant | 1 | 4,669 | Reason and nullable survivor line |

| Measure | All source events | Retained |
| --- | --- | --- |
| Events | 19,150,868 | 19,150,865 |
| Earliest UTC timestamp | 2005-02-14T00:00:07Z | 2005-02-14T00:00:07Z |
| Latest UTC timestamp | 2013-09-29T18:32:04Z | 2009-06-19T21:31:16Z |
| Continuous activity, May 6 through June 2009 | 153,471 | 153,471 |
| missing artist mbid | 602,166 | 602,166 |
| missing track mbid | 2,168,588 | 2,168,588 |
| artist name multiple ids | 1,280,046 | 1,280,046 |
| artist id multiple names | 54,416 | 54,416 |
| track name pair multiple ids | 479,005 | 479,005 |
| possible mojibake | 3,693 | 3,693 |
| replacement character | 80 | 80 |
| control character | 1,526 | 1,526 |
| Confirmed redundant copies | 1 | 0 |
| Repeated user/name/time groups from the full audit | 2 | 1 |

The four non-ID fields had zero missing values in the verified full audit. The retained table preserves each original field, so their missing counts remain zero. Quality flags can overlap. The before/after duplicate figures use the complete Phase 2 duplicate inventory, source fingerprint, byte recheck, disposition ledger and verification that the nonidentical pair survived.

## Decisions and traceability

- **One redundant copy.** The full audit located potential duplicates across the file. With the same verified input SHA-256, the cleaner rechecked the original UTF-8 field bytes of the audited lines, ignoring record terminators. It kept the earlier line and wrote the later copy with a survivor reference. Equal names, IDs or timestamps alone never trigger removal. Both events in the other same-user/name/time pair survived with their distinct recording IDs.
- **Two isolated timestamps.** Both the 2010 and 2013 records are available in quarantine, including their original timestamps and the reason. The later continuous May and June 2009 events remain eligible.
- **Identity flags.** A first pass found 2,295 artist names with multiple artist IDs, 131 artist IDs with multiple names and 4,517 artist/title pairs with multiple recording IDs, agreeing with Phase 2. A second pass flags every event matching each ambiguous key, including earlier occurrences. Blank identifiers keep their empty strings. These flags describe the full file and should be excluded from predictive inputs to prevent future information entering a chronological experiment.
- **Text.** All original Unicode values are preserved. No specific encoding repair had an approved, verified mapping. The cleaner applied zero text substitutions, tagged possible mojibake, replacement characters and control characters separately, and retained the original strings for later review.
- **Lineage.** Each private row preserves the six original string fields, one-based source line, input SHA-256, policy version and list of flags. The retained table adds a typed UTC timestamp. The two exclusion tables use the same reason/survivor schema. Parquet represents second-precision UTC times in milliseconds; readback cast them losslessly to the approved logical schema.

## Run, storage and publication

The real-data preflight used three 10,000-line windows near the start, middle and end of the file by byte position. These windows benchmark reader/writer behavior and are not a random sample for estimating quality rates. The sampled pass took 0.511 s at 58,693 rows/s, with 292.3 MiB process peak RSS.

The full conflict scan, classification, Parquet writing and logical readback took **432.7 s**, equivalent to **44,259 source rows/s**. Peak process RSS was **1516.0 MiB**, below the 4,096 MiB target. This timer excludes the preflight, separate file-checksum passes, notebook and final publication. The three Zstandard-compressed files total **534,958,981 bytes (510.18 MiB)**. The one-worker reader limits each batch to 100,000 rows or 16 MiB of source bytes. Cross-file conflict discovery retains distinct keys in memory and checks the RSS budget.

Read the current generation through `artifacts/metrics/data_cleaning.json`. Its three output paths, row counts, file and logical SHA-256 fingerprints, policy/configuration/code fingerprints and measurements identify one validated run. Unique generation filenames permit atomic switching of one manifest after every category passes readback, aggregate checks and the final source check. Do not concatenate all generations in the parent directories. A failed generation leaves the previous manifest and its files intact. An abrupt system termination can leave unreferenced files; the manifest remains the source of truth.

## Final integrity confirmation

The current manifest was created at `2026-12-02T00:31:18.834003+00:00`. It identifies one validated generation:

| Category | Rows | Bytes | File SHA-256 |
| --- | ---: | ---: | --- |
| cleaned | 19,150,865 | 534,946,708 | `fbf7c5ee2de42206756dc5b5479ae5d56215c8e3d0394b3f86177ec4b204f2d1` |
| quarantine | 2 | 7,604 | `8ab522d69fbbc2bf95ab91cfb9aa611f49d5d0785190c7eb1c23edab9b99eceb` |
| redundant | 1 | 4,669 | `48fbb70fdd836f0b45608f0f7b468dc872c9ed8362e5f22338d6256b1fe4ba26` |
| **Total** | **19,150,868** | **534,958,981** | — |

- Accounting is exact: 19,150,865 retained + 2 quarantined + 1 redundant = **19,150,868** source events, with every physical source line represented once.
- The source events TSV SHA-256 is `529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a`, matching the Phase 2 baseline. The profile TSV and raw README also match their baselines.
- The three file hashes above were recomputed independently from the published Parquet files and match the manifest. Logical SHA-256 values for all three outputs are recorded in the manifest.
- Provenance is preserved per row: six original string fields, one-based source line, input SHA-256, policy version and quality flags. Cleaned rows add a typed UTC timestamp; exclusion rows add a reason and optional survivor line.
- Configuration SHA-256 is `a5b8d1062198a70f94852fd55f20961d1194162897065815b64a935638dcd162`; implementation SHA-256 is `689700ee5eb530e9f8cdeb0e4349381d410b7f2ca3909a3f906980a4f3923d23`; policy is `phase2-approved-v1`.

## Validation and reproduction

The WSL Python 3.14.4 preflight passed 151 tests. After implementation, **156 tests passed**, including five new fixture tests for cross-chunk duplicates, repeated plays, text and ID preservation, different chunk sizes, publication failure and retained late-2009 activity. Ruff, pip check, environment imports and Git whitespace validation passed. The original events TSV, profile TSV and README matched their Phase 2 SHA-256 values. Private outputs, figures, metrics and credentials remain Git-ignored.

Notebook 05 executed in a fresh WSL kernel. It demonstrates the rules on fictional records, checks the published Parquet footers and coverage of every source-line reference, verifies the two conflicting same-second events survived, and reproduces the accounting. The two aggregate figures compare dispositions and overlapping retained flags. No real listener or song history appears in the notebook.

The 30,000-row benchmark and full execution completed without an accounting discrepancy. Initial lint findings were corrected. Jupyter emitted its kernel TCP transport warning, and Git emitted line-ending conversion notices for existing tracked files. Neither affected validation.

From the project root in the approved WSL environment:

```bash
python -m ml.preprocessing.cleaning
python -m pytest -q
python -m ruff check .
python -m jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.kernel_name=musicmatch-ai-linux notebooks/05_data_cleaning.ipynb
```

## Remaining limitations

- The 30,000-row preflight used three positional windows, not a random sample; dataset-wide quality rates come from the full audit, not from those windows.
- Missing identifiers remain: 602,166 events lack an artist MBID and 2,168,588 lack a track MBID. This step assigns no identities.
- Ambiguity remains for Step 3.3: 2,295 artist names map to multiple artist IDs, 131 artist IDs carry multiple names and 4,517 artist/title pairs map to multiple recording IDs. All affected events are flagged.
- Text anomalies are preserved, not repaired: 3,693 possible mojibake, 80 replacement characters and 1,526 control characters remain tagged for review.
- Two isolated late records (2010 and 2013) are quarantined from the primary view, and one byte-verified redundant copy is excluded. The nonidentical repeated user/name/time pair survives with both recording IDs.
- Timestamps are logically second-precision; Parquet stores them as milliseconds and readback casts them losslessly.
- The 432.7 s and 1516.0 MiB measurements describe one validated WSL run and exclude preflight, separate checksum passes, notebook execution and final publication.
- This step performed no identity resolution, chronology split, feature construction or model training. Step 3.3 later applied only namespace-separated identity keys to this approved output.

**Next gate.** Step 3.2 is approved. Step 3.3 — Song Identity Resolution — is completed and validated in [its own report](song_identity_report.md) and awaits owner approval; Step 3.4 is not authorized. No permanent identity assignment, splitting, feature construction or model training ran here.
