# MusicMatch AI — Full Dataset Quality Audit (Step 2.5)

**Phase 2, Step 2.5 — Full Dataset Quality Audit**

| Property | Value |
| --- | --- |
| Audit date | 1 December 2026 |
| Report timestamp | `2026-12-01T10:19:26Z` |
| Git revision | `6dabf7c` (branch `meng`) |
| Environment | WSL 2 Ubuntu, Python 3.14.4, NumPy 2.5.5 |
| Virtual environment | `/home/meng/.venvs/musicmatch-ai-linux` |
| Overall audit status | **PASS** (13/13 internal checks) |
| Machine-readable report | `artifacts/metrics/dataset_quality_audit.json` (Git-ignored) |
| Notebook | `notebooks/02_dataset_quality_audit.ipynb` |
| Helper / CLI | `ml/data_collection/audit_dataset.py` |
| Figures | `artifacts/figures/quality_audit/` (Git-ignored) |
| Unit tests | `tests/unit/test_dataset_audit.py` (46 synthetic tests) |

This report documents a **read-only** quality audit of every one of the
**19,150,868** published Last.fm 1K listening events. The audit identifies data
problems and establishes evidence for future preprocessing decisions. It does not
clean, deduplicate, repair, impute, filter, split or re-export the data, and it
does not collect MusicBrainz metadata or train any model.

---

## 1. Scope and boundaries

Performed:

- One streaming pass over the complete event file.
- Exact record accounting.
- Missing-value audit by column, separating empty, whitespace-only and
  invalid-format values.
- Full timestamp validation, range and temporal distribution.
- Encoding audit (decode failures, replacement characters, possible mojibake,
  control characters) without repair.
- Duplicate audit (exact duplicate records and repeated user–item–timestamp
  candidates), without deletion.
- MBID format validation (syntactic UUID shape only).
- Identity consistency checks (names ↔ MBIDs, provisional items ↔ track MBIDs).
- Catalog cardinality, activity distributions, matrix density and sparsity.
- Resource measurement and reproducibility checks.

Explicitly **not** performed:

- No modification of raw files; no cleaning, deduplication, repair or imputation.
- No production identifier mapping or processed dataset.
- No chronological train/validation/test split.
- No MusicBrainz metadata collection.
- No recommendation model training.
- No exposure of individual listening histories, demographics or credentials.
- No dependency installation, no lock-file change, no backend/frontend change.
- No commit or push.

---

## 2. Method and exactness contract

The audit reads the raw file **read-only** in one pass. The JSON classifies every
figure in `metrics.measurement_exactness` as **exact** or **hash-based**:

- **Exact** counts come from direct record counters or bounded dictionaries/sets:
  record accounting, missing values, format validity, timestamps, encoding,
  user/artist cardinalities and artist identity consistency.
- **Hash-based** counts compress values into 64-bit content hashes held in fixed
  preallocated buffers, then sort and count run lengths. This applies to record,
  provisional item, user–item, user–item–timestamp and track-MBID distinctness,
  matrix counts and all distributions derived from those run lengths. They are
  exact for the **stored 64-bit values**, not unconditionally exact for originals.
- **Candidate confirmation:** duplicate groups located by hash are re-read from
  only their original line numbers and compared byte-for-byte. No field values or
  listener identifiers are emitted.
- **Collision bound:** the union-bound upper bound is `n(n-1) / (2 · 2^64) =
  n(n-1) / 2^65`, valid if the salted Python hashes behave as independent uniform
  draws over 2^64 values. That is a model, not a cryptographic guarantee. For the
  largest audited set the bound is **9.94 × 10⁻⁶** (about one in 100,000). A
  Poisson approximation, slightly below the bound but marginally above the exact
  probability for a finite hash space, is reported in the JSON for context.
- **Read integrity:** the source size and modification time are checked before and
  after the pass and must be unchanged.
- **Independent integrity check:** a separate pass computed
  `SHA-256 = 529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a`,
  which matches the Step 2.3 baseline.

---

## 3. Record accounting

| Measure | Count |
| --- | ---: |
| Total physical records | 19,150,868 |
| Blank records | 0 |
| UTF-8 decode failures | 0 |
| Malformed field counts | 0 |
| Valid six-field records | 19,150,868 |
| Accounting invariant holds | **Yes** |
| Observed equals documented total | **Yes** |

All records are valid six-field UTF-8 rows: blank, decode-failure and malformed
counts are all zero. The accounting identity
`blank + decode + malformed + valid = total` holds exactly.

---

## 4. Missing values

Missing means **empty** (zero length) or **whitespace-only** (non-empty but blank
after trimming). Invalid format is reported separately.

| Column | Empty | Whitespace-only | Missing | Missing rate | Invalid format |
| --- | ---: | ---: | ---: | ---: | ---: |
| `user_id` | 0 | 0 | 0 | 0.0000% | 0 |
| `timestamp` | 0 | 0 | 0 | 0.0000% | 0 |
| `artist_mbid` | 602,166 | 0 | 602,166 | 3.1443% | 0 |
| `artist_name` | 0 | 0 | 0 | 0.0000% | 113 |
| `track_mbid` | 2,168,588 | 0 | 2,168,588 | 11.3237% | 0 |
| `track_name` | 0 | 0 | 0 | 0.0000% | 1,423 |

Key points:

- `user_id`, `timestamp`, `artist_name` and `track_name` are never missing.
- `track_mbid` is the largest coverage gap at **11.32%**; `artist_mbid` is
  **3.14%**.
- No whitespace-only values were found in any column.
- No MBID has an invalid UUID shape.
- The 113 `artist_name` and 1,423 `track_name` invalid-format counts are names that
  contain control characters (see Section 6), not missing values.

---

## 5. MBID validation (syntactic only)

| Field | Present | Blank | Valid format | Invalid format | Distinct present |
| --- | ---: | ---: | ---: | ---: | ---: |
| `artist_mbid` | 18,548,702 | 602,166 | 18,548,702 | 0 | 107,397 |
| `track_mbid` | 16,982,280 | 2,168,588 | 16,982,280 | 0 | 961,416 |

Every present MBID is a syntactically valid UUID. **This does not prove that the
identifier exists in MusicBrainz.** Existence would require a network lookup,
which is out of scope for Step 2.5. The distinction between *syntactic validity*
and *confirmed existence* must be preserved in all later reporting.

---

## 6. Timestamp audit and the documented end date

| Measure | Result |
| --- | ---: |
| Valid timestamps | 19,150,868 |
| Invalid-format timestamps | 0 |
| Blank timestamps | 0 |
| Earliest valid timestamp (UTC) | `2005-02-14T00:00:07Z` |
| Latest valid timestamp (UTC) | `2013-09-29T18:32:04Z` |
| Distinct dates | 1,589 |
| Distinct months | 55 |
| Distinct years | 7 |

### Events per year

| Year | Events |
| --- | ---: |
| 2005 | 1,070,656 |
| 2006 | 4,255,308 |
| 2007 | 5,358,216 |
| 2008 | 5,929,147 |
| 2009 | 2,537,539 |
| 2010 | 1 |
| 2013 | 1 |

### Discrepancy investigation

The local `README.txt` states the dataset covers listening habits "till May, 5th
2009". The audit measured **153,473 events after `2009-05-05T23:59:59Z`**:

| Period | Events | Interpretation |
| --- | ---: | --- |
| May 2009 after the 5th (May 6–31) | 97,874 | Continuous late-May activity |
| June 2009 | 55,597 | Continuous coverage through 19 June 2009 |
| August 2010 | 1 | Isolated outlier |
| September 2013 | 1 | Isolated outlier |

Continuous coverage therefore runs through **June 2009**, already beyond the
documented end. The two 2010/2013 records are single isolated events, not a second
collection period, and should be reviewed as timestamp outliers rather than taken
as evidence that the dataset spans 2013. The documented end date is **approximate**;
the observed maximum is the defensible fact.

---

## 7. Encoding audit

| Measure | Count |
| --- | ---: |
| Non-ASCII records | 1,154,408 |
| Replacement-character (U+FFFD) records | 80 |
| Possible mojibake records (`Ã`, `Â`, `â€`, U+FFFD) | 3,693 |
| Control-character records | 1,526 |
| Control-character occurrences | 1,957 |
| UTF-8 decode failures | 0 |

No text was repaired, normalised or substituted. Non-ASCII content is expected
because the catalogue contains non-Latin scripts; it is not itself an error. The
actionable signals are the 80 replacement-character records, the 3,693 possible
mojibake records and the 1,526 control-character records. A repair policy is a
separate, reviewed decision.

---

## 8. Duplicate audit

| Measure | Count |
| --- | ---: |
| Valid records | 19,150,868 |
| Distinct records | 19,150,867 |
| Exact duplicate records | 1 |
| Exact duplicate rate | 5.22 × 10⁻⁶ % |
| Exact duplicate groups | 1 |
| Max exact multiplicity | 2 |
| User–item–timestamp events | 19,150,868 |
| Distinct user–item–timestamp | 19,150,866 |
| Repeated user–item–timestamp candidates | 2 |
| Max user–item–timestamp multiplicity | 2 |
| Distinct user–item pairs | 4,618,291 |

The dataset is almost completely free of exact raw duplicates: exactly one record
is an identical copy of another. This was confirmed by a byte-level re-read of the
two candidate lines; they are identical in all six fields. The two repeated
user–item–timestamp candidates were also confirmed against their original lines:

- one group is the same byte-identical duplicate pair shown above;
- the other group differs **only** in `track_mbid`, while `user_id`, `timestamp`,
  `artist_name` and `track_name` match.

That identifier ambiguity is reported, never silently resolved. Repeated listening
is normal human behaviour and is **not** assumed to be an error; these are
candidates for review, not automatic deletions.

---

## 9. Identity consistency

| Relationship | Groups with multiple values | Total groups |
| --- | ---: | ---: |
| Artist MBID → artist names | 131 | 107,397 |
| Artist name → artist MBIDs | 2,295 | 104,603 |
| Provisional item → track MBIDs | 4,517 | 956,899 |

- Maximum names per artist MBID: **2**.
- Maximum MBIDs per artist name: **7**.
- Maximum track MBIDs per provisional item: **6**.

These groups are **reported, not merged**. Multiple names for one MBID usually
reflect aliases, transliterations or spelling drift; multiple MBIDs for one name
usually reflect re-identification across releases. The 4,517 items with several
track MBIDs are exactly the cases a future permanent mapping must resolve.

---

## 10. Catalog and activity distributions

| Catalog measure | Observed | Reference |
| --- | ---: | ---: |
| Distinct users | 992 | 992 published |
| Distinct artist names | 174,091 | — |
| Distinct artist MBIDs | 107,397 | — |
| Distinct track MBIDs | 961,416 | — |
| Distinct provisional items | 1,500,661 | — |
| Distinct observed user–item pairs | 4,618,291 | — |

- Events with a provisional item: 19,150,868 (all records).
- Events excluded for blank names: 0.
- Interaction events: 19,150,868.

### Activity per user

| Statistic | Events per user |
| --- | ---: |
| Users | 992 |
| Mean | 19,305.31 |
| Median | 11,551 |
| Min | 2 |
| Max | 183,103 |
| p90 | 47,159.30 |
| p95 | 63,596.30 |
| p99 | 113,183.66 |

### Activity per provisional item

| Statistic | Events per item |
| --- | ---: |
| Items | 1,500,661 |
| Mean | 12.76 |
| Median | 2 |
| Min | 1 |
| Max | 3,992 |
| p90 | 23 |
| p95 | 46 |
| p99 | 186 |

### Long-tail coverage

| Most popular items | Items (k) | Share of all events |
| --- | ---: | ---: |
| Top 1% | 15,007 | 31.8667% |
| Top 5% | 75,034 | 58.6624% |
| Top 10% | 150,067 | 71.1604% |
| Top 20% | 300,133 | 82.9044% |

The top 10 artist names cover 3.69% of events by name and 3.81% by MBID; the top
10 provisional items cover only 0.17% of events. The catalogue is extremely
long-tailed.

---

## 11. User–item matrix density and sparsity

| Measure | Value |
| --- | ---: |
| Users | 992 |
| Items | 1,500,661 |
| Observed user–item pairs | 4,618,291 |
| Possible user × item cells | 1,488,655,712 |
| Density | 0.0031023231 (0.3102323%) |
| Sparsity | 0.9968976769 (99.6897677%) |

The matrix is **implicit**: a non-zero cell means the user listened to the item at
least once. Density and sparsity are exact complements. At roughly **0.31%**
density, dense storage is not viable; sparse matrices and explicit cold-start
fallbacks are required.

---

## 12. Performance and resource usage

| Measure | Value |
| --- | ---: |
| Elapsed time | 343.837 s (≈ 5 min 44 s) |
| Throughput | 55,697.6 records/s |
| Peak resident memory | 2,700,412 KB (≈ 2.58 GiB) |
| Fixed buffer capacity | 19,150,868 records |
| Buffer arrays | 8 × `int64` hash buffers + 2 × `int32` line buffers |
| Approx. buffer bytes | 1,532,069,440 B (≈ 1.43 GiB, upper-bound estimate) |
| Sampling | None — every record audited |
| Hash-collision probability upper bound | 9.94 × 10⁻⁶ |
| Hash-collision Poisson approximation (context) | 9.94 × 10⁻⁶ |
| Largest hash-based set | 19,150,868 values |

The fixed numeric buffers dominate memory. No processed dataset or sampled dataset
was written. The peak resident value is the operating-system high-water mark for
the whole process, not a per-structure estimate.

---

## 13. Internal consistency checks

All 13 checks are **true**:

1. Record count matches the documented total.
2. Accounting invariant holds.
3. Source file unchanged during the pass.
4. Missing-rate arithmetic is consistent.
5. MBID accounting is consistent.
6. Timestamp accounting is consistent.
7. Monthly counts sum to the valid timestamp total.
8. Yearly counts sum to the valid timestamp total.
9. Hourly counts sum to the valid timestamp total.
10. Distinct counts are bounded by record counts.
11. Identity counts are bounded by group counts.
12. Matrix consistency holds.
13. Density and sparsity are exact complements.

The notebook independently recomputes derived quantities and prints
`AGREEMENT: PASS — notebook values are consistent with dataset_quality_audit.json`.

---

## 14. Evidence-based preprocessing recommendations (not applied)

| Issue | Evidence | Candidate strategy | Advantages | Limitations / cautions |
| --- | --- | --- | --- | --- |
| Blank `track_mbid` (11.32%) | Section 5 | Use `(artist_name, track_name)` provisional key; attach MBID when available | Keeps interactions usable | Name collisions; not a permanent identity |
| Blank `artist_mbid` (3.14%) | Section 5 | Name-based fallback for artist identity | Recovers coverage | Fragmentation across spellings |
| No invalid MBIDs | Section 5 | Keep syntactic check as a gate | Clean joins | Does not prove existence |
| Possible mojibake (3,693 records) | Section 7 | Detect → review → repair with an explicit reversible rule | Better text matching | Repair can corrupt correct text |
| Control characters (1,526 records) | Section 7 | Inspect, then strip or reject | Cleaner fields | Risk of removing legitimate content |
| Exact duplicate (1 record) | Section 8 | Remove redundant copy in a tested pipeline | Avoids double counting | Preserve an audit trail |
| Repeated user–item–timestamp (2) | Section 8 | Keep or aggregate to counts | Preserves genuine replays | Changes model semantics |
| Identity inconsistencies | Section 9 | Reviewed MBID → canonical-name map | Catalog coherence | Manual review cost; mapping errors propagate |
| Extreme sparsity (99.69%) | Section 11 | Sparse matrices + implicit-feedback models | Memory-efficient | Cold start still needs fallbacks |
| Late/outlier timestamps | Section 6 | Document approximate coverage; review outliers | Honest provenance | Does not change the data |
| Missing demographics | Not used | Do not join or expose demographics | Privacy protection | Limits content-based features |

Recommended order for a future preprocessing step:

1. Freeze and version this audit report as evidence.
2. Decide the identifier policy (MBID vs provisional name key).
3. Decide the duplicate policy (exact copies vs repeated listens).
4. Decide the encoding policy (detect → review → repair).
5. Build and test a preprocessing pipeline that reruns these audit invariants.
6. Re-verify record accounting after preprocessing.

---

## 15. Limitations

- MBID checks are **syntactic only**; MusicBrainz existence is not asserted.
- High-cardinality distinct counts are hash-based and classified as such in the
  JSON. They are exact for the stored 64-bit values and carry a model-based
  collision upper bound; they are not unconditionally exact for original values.
- Duplicate candidates were confirmed from original bytes, but repeated listens
  are not treated as errors without a separate reviewed policy.
- The provisional `(artist_name, track_name)` key is not a permanent identity.
- Encoding, whitespace, missing identifiers and duplicates are measured, never
  fixed.
- The documented collection end date is approximate; two extreme timestamps exist.
- No train/validation/test split, metadata collection or model training occurred.
- The audit does not evaluate recommendation quality.

---

## 16. Reproduction

From the repository root inside the approved WSL environment:

```bash
source /home/meng/.venvs/musicmatch-ai-linux/bin/activate

# Full audit (one streaming pass, ~6 minutes, writes ignored JSON report)
python -m ml.data_collection.audit_dataset \
  --output artifacts/metrics/dataset_quality_audit.json

# Execute the notebook from a fresh kernel
python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.kernel_name=musicmatch-ai-linux \
  --ExecutePreprocessor.timeout=900 \
  notebooks/02_dataset_quality_audit.ipynb

# Tests and lint
python -m pytest tests/ -q
python -m ruff check .
```

The JSON report and figures live under `artifacts/`, which is Git-ignored. Raw
dataset files are never modified.

---

## 17. Next step

Step 2.5 is complete and its hash-counting clarification is resolved. Step 2.6 —
**MusicBrainz Metadata Pilot** — is also complete after the owner configured a
real local `.env` contact. Final verification (2 December 2026) reports
lookup, genre and tag coverage separately for the popular, medium and long-tail
strata, with design-based population estimates (lookup success 99.91%, genres
46.12%, tags 49.09% of the MBID pool). The pilot found 299 of 300 seeded MBIDs and
classified 6 of 30 blank-MBID searches as high-confidence advisory candidates —
not verified identities — without permanent assignment. The generated report
passes 16/16 checks and the notebook passes 30/30 JSON-agreement assertions.
Evidence is in `docs/musicbrainz_metadata_report.md` and
`artifacts/metrics/metadata_pilot.json`. The raw dataset remains intact and is
ready for a separately approved preprocessing step, not for production training.
