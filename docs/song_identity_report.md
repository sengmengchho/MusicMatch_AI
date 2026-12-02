# Step 3.3 · Song Identity Resolution

**2 December 2026 · Step 3.3 approved.** Step 3.2 is approved. Identity resolution accounted for all 19,150,865 cleaned listening events and published a deterministic, namespace-separated identity Parquet. [Step 3.4 chronological splitting](chronological_splitting_report.md) is completed and validated, awaiting owner approval; Step 3.5 is not authorized. Last.fm listening events and MusicBrainz metadata remain separate.

## Input and preflight
- Cleaned input (approved Step 3.2 output): `data/interim/cleaned/bb7e796334e94a47ae17e8833a624d81.parquet` (534,946,708 bytes, SHA-256 `fbf7c5ee2de42206756dc5b5479ae5d56215c8e3d0394b3f86177ec4b204f2d1`, 19,150,865 rows; manifest `artifacts/metrics/data_cleaning.json`, created `2026-12-02T00:31:18.834003+00:00`, policy `phase2-approved-v1`).
- Raw baseline integrity (all confirmed equal to approved hashes): `data/raw/lastfm-dataset-1K/README.txt`, `userid-profile.tsv`, `userid-timestamp-artid-artname-traid-traname.tsv`.
- Environment: WSL Ubuntu, Python 3.14.4, NumPy 2.5.5, pandas 3.0.6, PyArrow 26.0.1, SciPy 1.18.1, scikit-learn 1.9.1, implicit 0.7.3, Matplotlib 3.11.2; free disk ~128.43 GiB at preflight time.
- Test baseline before Step 3.3 changes: 156 tests passing (per prior checkpoint); Step 3.3 adds 7 deterministic unit tests (total 163 passing in final validation).

## Identity policy (unchanged from approved policy/config)
- Two namespaces only: `recording_mbid` and `artist_track_tuple`. They are never merged.
- Valid recording MBIDs (syntactically valid UUIDs, canonicalized to lowercase form) map to `recording_mbid:v1:<canonical-uuid>`.
- Missing or invalid recording MBIDs fall back to `artist_track_tuple:v1:<sha256 of length-prefixed normalized artist and track names>` using approved normalization: Unicode NFC, trimmed outer whitespace, case/accent/punctuation preserved.
- Different recording MBIDs remain distinct even when normalized artist/title text matches.
- Ambiguous identities are preserved and flagged (not resolved); no external MusicBrainz search candidates are assigned as permanent identities.
- All original fields, `source_sha256`, `source_line`, `policy_version`, `quality_flags`, and `timestamp_utc` are preserved.

## How resolution was done (implementation notes)
- Implementation: `ml/preprocessing/identity.py` (plus `tests/unit/test_song_identity.py`, `notebooks/06_song_identity_resolution.ipynb`).
- Two-pass design:
  1. **Exact scan (analysis):** build exact catalogs and ambiguity structures over normalized strings/tuples (artist names, artist IDs, valid MBIDs, pairs seen with/without MBIDs, conflict groups). No estimates for event/group counts.
  2. **Publication pass:** stream the cleaned Parquet in bounded batches, append/extend `quality_flags` with identity flags, write a new identity-resolved Parquet (`data/interim/identity_resolved/*.parquet`) and publish the manifest atomically (manifest switched last).
- Determinism/collision safety: namespace keys are built from length-prefixed UTF-8 components hashed with SHA-256; output order is governed by the cleaned input stream and source-line provenance is preserved. Chunk size does not change derived keys or digest agreement (validated by tests).

## Published outputs
- Identity Parquet: `data/interim/identity_resolved/1729d8a4c29e44b5834bd7097b30b466.parquet` (954,311,795 bytes, SHA-256 `cbb913783de64a38fba765f9cfab21a8296054a38b1cee52fd8aaa79e1f5d696`).
- Manifest: `artifacts/metrics/song_identity.json` (created `2026-12-02T06:21:07.459290+00:00`, policy `phase2-approved-v1`, configuration SHA-256 `a5b8d1062198a70f94852fd55f20961d1194162897065815b64a935638dcd162`, implementation SHA-256 `14c2c6283bdb984c0ea8a1bed4a708acb47aa1a75a69887c20cb095e881b2c54`).
- Figures: `artifacts/figures/song_identity/01_namespace_events.png`, `02_keys_and_events.png`, `03_ambiguity_groups.png`, `04_identity_flags.png`.
- Executed notebook: `notebooks/06_song_identity_resolution.ipynb` (executed from a fresh kernel; final cell prints `AGREEMENT: PASS`).

## Results (measured, full run)
From `artifacts/metrics/song_identity.json` (19,150,865 cleaned events, zero event loss):

### Event accounting (exact)
- Total events: **19,150,865**
- Namespace events: `recording_mbid` **16,982,277** (88.68%), `artist_track_tuple` **2,168,588** (11.32%)
- Events with identity key: **19,150,865**; without identity key: **0**
- `events_missing_recording_mbid`: 2,168,588; `events_invalid_recording_mbid`: 0; `events_without_usable_fallback_names`: 0

### Catalog before/after (exact over normalized inputs)
**Before (normalized catalog view):**
- Normalized artist names: **174,089**
- Normalized artist–title pairs: **1,500,647**
- Valid recording MBIDs: **961,416**
- Artist MBIDs observed: **107,397**
- Pairs seen with any valid recording MBID: **956,898**
- Pairs without any valid recording MBID (fallback-only pairs): **543,786**
- Events with valid recording MBID: **16,982,277**; events without valid recording MBID: **2,168,588**

**After (namespace-separated identity keys):**
- `recording_mbid` namespace keys: **961,416**
- `artist_track_tuple` namespace keys: **543,786**
- Total namespace-separated identity keys: **1,505,202**
- Events with identity key: **19,150,865**; without identity key: **0**

Notes on “before” vs raw string audits (important): approved normalization (NFC + trim, case/punct preserved) collapses a small number of raw string variants. Compared with a raw-string pair audit, normalization yields **14 fewer normalized artist–title pairs** and **2 fewer normalized artist names**, producing **1 additional normalized conflict group** and **9 additional flagged conflict events** in the normalized view. All 961,416 recording MBIDs remain distinct. This is reported (not hidden) as an expected effect of approved normalization.

### Ambiguity preserved (exact groups/events)
- Artist names with multiple artist IDs: **2,295**
- Artist IDs with multiple artist names: **131**
- Artist–title pairs with multiple recording MBIDs: **4,518** (events requiring review tied to this/related flags: see below)
- Recording MBIDs with multiple artist–title pairs: **304**
- Fallback pairs also seen with any recording MBID: **37**
- Events requiring identity review (union of identity flags): **489,021** (≈2.553% of cleaned events)

Identity flags (new flags added by Step 3.3; existing Step 3.2 flags preserved):
- `identity_invalid_recording_mbid`: **0**
- `identity_unusable_fallback_name`: **0**
- `identity_mbid_multiple_artist_title`: **9,738**
- `identity_pair_multiple_recording_mbids`: **479,014**
- `identity_fallback_pair_seen_with_mbid`: **437**

### Measurement exactness
- Event counts: exact.
- Catalog/ambiguity group counts: exact over full normalized strings/tuples.
- Identity key uniqueness counts: exact over derived keys (SHA-256 over length-prefixed normalized components). A model upper bound for 256-bit hash collisions over the derived key set is reported in the manifest for transparency (not used as an estimate for event/group counts).

## Runtime, throughput, peak memory, storage
From `artifacts/metrics/song_identity.json` and the full-run measurement:
- Timings (seconds): analysis **82.1353**, write **265.7434**, readback **45.1409**, measured processing total (manifest `seconds`) **393.0762**. The full command wall clock was **453.26 s**, including startup, raw/cleaned hash verification and disk checks.
- Throughput: **≈48,720.5 rows/s** over measured processing; **≈42,251 rows/s** over full-command wall clock.
- Peak RSS: **2492.13 MiB** (well under the 4096 MiB target).
- Storage: identity Parquet **954,311,795 bytes** (+≈399.94 MiB vs cleaned 534,946,708 bytes). No new uncompressed intermediate dataset was retained; the published Parquet is the deliverable.

## Validation evidence
- `python -m pytest tests/ -q` → **163 passed, 1 warning** (OpenBLAS thread warning only).
- `python -m ruff check .` → All checks passed.
- `python -m pip check` → No broken requirements.
- `python scripts/check_environment.py` → `OVERALL: PASS` (pytest/ruff reported by the script).
- Notebook 06 executed from a fresh kernel; final checks printed `AGREEMENT: PASS` and all asserted checks true (row count, unique `source_line` range 1..19,150,868 coverage is consistent with preserved provenance; namespace counts match manifest; output hash matches manifest).
- `git diff --check` → clean (no whitespace errors).

## What was not done (explicit)
- No changes to Step 3.1/3.2 datasets or approved policies/config.
- No external MusicBrainz lookup/candidate assignment performed.
- No chronology splitting, feature construction, sparse matrices, model training, dependency changes, commits, or pushes.
- No private/unsafe data exposure beyond existing repo outputs.

## Next gate
Step 3.3 is approved. [Step 3.4 — Chronological Splitting and Leakage Prevention](chronological_splitting_report.md) is completed and validated, awaiting owner approval. **Step 3.5 — User–Item Mappings and Sparse Matrices — is not authorized.** Each subsequent step can proceed only under explicit authorization and must preserve identity namespaces, provenance and no-leakage guarantees.