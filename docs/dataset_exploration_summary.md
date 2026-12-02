# Dataset exploration summary — Step 2.4

This document summarizes the **sample-level** exploratory analysis performed in
Phase 2, Step 2.4. It supplements `docs/dataset_inventory.md`, which holds the
full-file verification evidence from Step 2.3.

> **Scope boundary.** Every number below is a descriptive observation from a
> single reproducible random sample of **100,000 events** (out of 19,150,868).
> It is **not** a full-dataset statistic, **not** a training statistic, and it
> involved **no** cleaning, deduplication, encoding repair, imputation, permanent
> ID resolution, filtering, Parquet conversion, split creation, metadata
> collection or model training.

## Deliverables

| Artifact | Path | Git |
| --- | --- | --- |
| Notebook | `notebooks/01_dataset_exploration.ipynb` | Tracked |
| Reusable helper | `ml/data_collection/explore_dataset.py` | Tracked |
| Unit tests | `tests/unit/test_dataset_exploration.py` | Tracked |
| Exploration report | `artifacts/metrics/dataset_exploration.json` | Ignored |
| Figures | `artifacts/figures/exploration/` (13 PNG) | Ignored |
| This summary | `docs/dataset_exploration_summary.md` | Tracked |

## Sampling method

- Population: the verified 19,150,868 physical event records.
- Selection: `random.Random(42).sample(range(N), 100_000)`, uniform **without
  replacement**, then sorted ascending into a zero-based position plan.
- Execution: **one** streaming pass over the file. Only the selected positions
  are retained; the sample is never written to disk.
- Decoding: strict UTF-8. Decode failures and six-field parse failures are
  counted and excluded, never silently substituted.
- Guards: the observed physical-record count must equal the verified total, and
  the source size/mtime must not change during the read.
- Fingerprint: SHA-256 over each selected record's 8-byte big-endian position
  plus its line-ending-stripped original bytes, in ascending position order.

### Sample accounting

| Measure | Result |
| --- | ---: |
| Requested sample size | 100,000 |
| Selected records | 100,000 |
| Analyzable six-field records | 100,000 |
| Strict UTF-8 decode failures | 0 |
| Malformed field-count records | 0 |
| Excluded records | 0 |
| Observed full-file records | 19,150,868 |
| Accounting invariant | PASS |
| Source unchanged during read | True |

Sample fingerprint:

```text
dc4351758234ebcf4321c8ed64302b5c1e3b27d4d3387b49afb4b184f191d14d
```

The same fingerprint was reproduced independently by
`python -m ml.data_collection.explore_dataset` (see "Reproducibility" below).

## Measured findings

### Size and activity

| Measure | Result |
| --- | ---: |
| Sampled events | 100,000 |
| Distinct sampled listeners | 958 |
| Distinct nonblank artist MBIDs | 17,463 |
| Distinct exact artist-name strings | 19,905 |
| Distinct nonblank track MBIDs | 62,301 |
| Distinct provisional `(artist, track)` items | 72,879 |
| Events per user — mean | 104.38 |
| Events per user — median | 63.5 |
| Events per user — min / max | 1 / 927 |
| Events per user — p90 / p95 / p99 | 243.3 / 344.65 / 589.15 |

Listening activity is right-skewed: the median listener contributes about 64
sampled events while the most active contributes 927. Because sampling is per
**event**, highly active listeners are over-represented by design.

### Popularity concentration

| Measure | Result |
| --- | ---: |
| Top-10 artist-name groups' share of named-artist events | 3.69% |
| Top-10 provisional items' sampled event counts | 25, 24, 24, 24, 20, 19, 19, 18, 18, 18 |
| Top 1% of items → share of eligible events | 6.267% |
| Top 5% of items → share of eligible events | 18.157% |
| Top 10% of items → share of eligible events | 27.374% |
| Top 20% of items → share of eligible events | 41.697% |

The item distribution is long-tailed: a small head receives many events and a
large tail receives few. The curve is descriptive; no power-law test was run.

### Time coverage

| Measure | Result |
| --- | --- |
| Valid parsed timestamps | 100,000 |
| Timestamp parsing failures | 0 |
| Earliest sampled timestamp (UTC) | 2005-02-14T02:48:23+00:00 |
| Latest sampled timestamp (UTC) | 2009-06-19T18:06:06+00:00 |
| Calendar months represented | 53 |

> **Provenance note.** The local `README.txt` documents collection "till May,
> 5th 2009", but sampled events extend to **19 June 2009**. The documented end
> date is therefore approximate, not a hard cutoff. The notebook reports this
> discrepancy rather than repeating the README claim.

### Missing metadata

Convention: **missing = null or blank after trimming whitespace**.

| Column | Missing | Missing rate | Null | Blank |
| --- | ---: | ---: | ---: | ---: |
| `user_id` | 0 | 0.000% | 0 | 0 |
| `timestamp` | 0 | 0.000% | 0 | 0 |
| `artist_mbid` | 3,183 | 3.183% | 0 | 3,183 |
| `artist_name` | 0 | 0.000% | 0 | 0 |
| `track_mbid` | 11,338 | 11.338% | 0 | 11,338 |
| `track_name` | 0 | 0.000% | 0 | 0 |

Track MBIDs are far more often blank than artist MBIDs. A nonblank MBID is not
proof of a valid identifier; format validation is deferred to Step 2.5.

Possible mojibake markers were found in **9** sampled text values
(`artist_name` + `track_name`). This is an observation only; no text was repaired.

### User–item matrix

Using the provisional exact `(artist_name, track_name)` key (both nonblank):

| Measure | Result |
| --- | ---: |
| Eligible users | 958 |
| Eligible provisional items | 72,879 |
| Eligible interaction events | 100,000 |
| Distinct observed user–item pairs | 94,533 |
| Possible user–item pairs | 69,818,082 |
| Density | 0.001354 (≈ 0.1354%) |
| Sparsity | 0.998646 (≈ 99.8646%) |

The matrix is extremely sparse: only about one in 739 possible user–item pairs
was observed. This motivates sparse storage and explicit cold-start fallbacks.

## Figures (13)

Saved under `artifacts/figures/exploration/` (Git-ignored):

1. `01_user_activity_histogram.png` — per-user sampled activity (log y).
2. `02_user_activity_boxplot.png` — activity spread (log x).
3. `03_top_artists.png` — top artist-name groups (anonymised rank labels).
4. `04_top_songs.png` — top provisional items (anonymised rank labels).
5. `05_item_popularity_curve.png` — rank vs frequency (log–log).
6. `06_cumulative_item_coverage.png` — cumulative coverage curve.
7. `07_monthly_activity.png` — events by calendar month.
8. `08_weekday_activity.png` — events by weekday (UTC).
9. `09_hourly_activity_utc.png` — events by UTC hour.
10. `10_missing_value_rates.png` — missing rate per column.
11. `11_track_mbid_availability.png` — track MBID present vs blank.
12. `12_artist_mbid_availability.png` — artist MBID present vs blank.
13. `13_synthetic_interaction_matrix.png` — synthetic 3×4 user–item heatmap.

Artist and track labels are shown as anonymised ranks, not real names, to respect
the dataset's non-commercial terms and to keep tracked outputs free of
redistributed catalogue content. No user IDs or demographic values are shown.

## Validation

Notebook executed start-to-finish with the approved kernel:

```bash
source /home/meng/.venvs/musicmatch-ai-linux/bin/activate
python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.kernel_name=musicmatch-ai-linux \
  --ExecutePreprocessor.timeout=900 \
  notebooks/01_dataset_exploration.ipynb
```

- 36 code cells executed in order, **0 errors**.
- 12 internal consistency checks passed → overall exploration status **PASS**.
- JSON report is valid, finite and JSON-safe; all 12 checks recorded `true`.
- Full unit suite: **53 passed** (30 pre-existing + 23 new exploration tests).

The notebook's internal checks cover: sample size respected, sample accounting,
source unchanged, observed total matches verified, user/artist/item activity
sums, temporal sums, missing/non-missing sums, non-decreasing coverage,
density + sparsity = 1, and pair-count bounds.

## Reproducibility and scans

The Step 2.4 validation used **three** full-file streaming scans:

1. First notebook execution (initial run).
2. A separate CLI reproducibility pass
   (`python -m ml.data_collection.explore_dataset`), which wrote
   `artifacts/metrics/dataset_exploration_reproducibility.json` (Git-ignored).
3. A final notebook re-execution after correcting the temporal-provenance
   narrative.

All three scans produced the identical fingerprint:

```text
dc4351758234ebcf4321c8ed64302b5c1e3b27d4d3387b49afb4b184f191d14d
```

## Limitations carried forward

- Uniform **event** sampling over-represents highly active listeners and popular
  items; the sample is not a uniform sample of users or songs.
- Sample popularity ranks, missing rates and sparsity are not full-dataset values.
- The provisional `(artist_name, track_name)` key is not a permanent identity:
  spelling variants split one entity and shared titles merge distinct ones.
- Blank MBIDs are counted as missing, but nonblank MBIDs are not validated.
- The final observation month is incomplete and is not compared as a full month.
- No cleaning, imputation, deduplication, split, Parquet export, metadata
  collection or model training was performed.

## Open questions for Step 2.5

1. Full-dataset missing-value rates for all six columns.
2. Full timestamp range and invalid-timestamp count.
3. Full strict-UTF-8 failure count and where anomalies concentrate.
4. Duplicate-event candidates vs legitimate repeated plays.
5. Nonblank-but-malformed MBIDs.
6. Artist/recording identity consistency across names and MBIDs.
7. Full distinct-user and distinct-item counts.
8. Realistic MusicBrainz metadata coverage.
9. Chronological split design and validation/test reservation.
10. Defensible minimum-activity and item-support thresholds (training data only).
