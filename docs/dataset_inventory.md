# Dataset inventory — Last.fm 1K

This file records the primary dataset's provenance and the actual Step 2.3
verification evidence. It deliberately separates four kinds of information:

1. **Publisher-reported facts** — taken from Zenodo and the dataset README.
2. **Previous agent findings** — inherited observations that were not remeasured earlier.
3. **Newly measured Step 2.3 results** — produced by the approved verifier and standard tools.
4. **Unverified items** — deferred to Step 2.4 or Step 2.5.

No raw user IDs, listening histories or individual demographic records are
reproduced here.

## 1. Publisher-reported information

Verified from the Zenodo record on 30 November 2026:

| Field | Value | Source |
| --- | --- | --- |
| Dataset name | lastfm Music Recommendation Dataset / lastfm-1K | Zenodo record |
| Local folder name | `lastfm-dataset-1K` | Local `README.txt` |
| Original author / creator | Òscar Celma, Music Technology Group (MTG/UPF) | Zenodo record and local README |
| Source URL | https://zenodo.org/records/6090214 | Zenodo |
| DOI | `10.5281/zenodo.6090214` | Zenodo |
| Zenodo version | Version 1.2, published 1 March 2010 | Zenodo record header |
| Local 1K data version | Version 1.0, March 2010 | Local `README.txt` |
| Collection method | `<user, timestamp, artist, song>` tuples from the Last.fm API `user.getRecentTracks` method | Zenodo and local README |
| Historical coverage | Whole listening habits until 5 May 2009; nearly 1,000 users | Zenodo and local README |
| Publisher archive | `lastfm-dataset-1K.tar.gz`, 672.7 MB, MD5 `a79a6808f54f73354789a9fb02cb1e41` | Zenodo file list |
| Events TSV reference MD5 | `64747b21563e3d2aa95751e0ddc46b68` | Zenodo and local README |
| Profile TSV reference MD5 | `c53608b6b445db201098c1489ea497df` | Zenodo and local README |
| Publisher event lines | 19,150,868 | Zenodo and local README |
| Publisher unique users | 992 | Zenodo and local README |
| Publisher artists with MBID | 107,528 | Zenodo and local README |
| Publisher artists without MBID | 69,420 | Zenodo and local README |
| Expected event fields | 6, tab-separated | Zenodo and local README |

The archive MD5 is recorded for provenance only. No `.tar.gz` archive is present
locally, so that checksum was not verified in Step 2.3. The dataset was **not**
downloaded again.

### Required citation and attribution

- Credit Last.fm: https://www.last.fm
- Credit the dataset creator: Òscar Celma, *Last.fm Music Recommendation Dataset*,
  DOI `10.5281/zenodo.6090214`.
- Zenodo marks the license as **Other (Non-Commercial)**. The publisher states the
  data is distributed with Last.fm permission for **non-commercial use**.
- Commercial users must contact Last.fm partners, and Last.fm API terms of service
  apply: http://www.last.fm/api/tos
- Zenodo states that referencing the Last.fm webpage is required; citing Celma's
  2010 book chapter is optional. Formal citation text is recorded in the JSON report.
- MusicBrainz enrichment remains subject to its own API policy and is not part of
  this step.

## 2. Previous agent findings

These were inherited before Step 2.3 and are not treated as new measurements:

| Finding | Status before Step 2.3 |
| --- | --- |
| Event line count reported as 19,150,868 | Previously reported; now independently verified |
| Some empty track MBIDs in the first rows | Previously observed; now confirmed at sample level only |
| Some artist names visually appeared as mojibake | Previously observed; now flagged by a bounded sample heuristic only |
| Full missing-value percentages | Not measured |
| Full timestamp range | Not measured |

## 3. Newly measured Step 2.3 results

Verification date: **30 November 2026**
Report timestamp: `2026-11-30T12:39:05Z`
Verification script version: `1.0.0`
Git revision: `6dabf7c`
Elapsed time: **68.514 seconds**
Overall status: **PASS**
Failed checks: **none**

Command executed from the repository root in the approved WSL environment:

```bash
source /home/meng/.venvs/musicmatch-ai-linux/bin/activate
python -m ml.data_collection.verify_dataset \
  --data-dir data/raw/lastfm-dataset-1K \
  --output artifacts/metrics/dataset_verification.json
```

Generated report (ignored by Git):
`artifacts/metrics/dataset_verification.json`

### Expected versus actual

| Property | Expected / reference | Actual measured result | Status |
| --- | --- | --- | --- |
| Events file size | 2,529,193,595 bytes | 2,529,193,595 bytes | MATCH |
| Profile file size | 37,842 bytes | 37,842 bytes | MATCH |
| README file size | 2,235 bytes | 2,235 bytes | MATCH |
| Events MD5 | `64747b21563e3d2aa95751e0ddc46b68` | `64747b21563e3d2aa95751e0ddc46b68` | MATCH |
| Profile MD5 | `c53608b6b445db201098c1489ea497df` | `c53608b6b445db201098c1489ea497df` | MATCH |
| README MD5 | No publisher reference | `68c0b098a0dce45d7508a6a3e12a55ca` | REFERENCE_NOT_AVAILABLE |
| Event count | 19,150,868 | 19,150,868 | MATCH |
| Unique users | 992 | 992 | MATCH |
| Event schema | 6 fields per nonblank record | 19,150,868 of 19,150,868 records had 6 fields | PASS |
| Blank event records | 0 implied by publisher count | 0 | PASS |
| Too-few-field records | 0 implied | 0 | PASS |
| Too-many-field records | 0 implied | 0 | PASS |

### Local file inventory and fingerprints

| File | Exists | Regular | Readable | Bytes | Human | Local MD5 | Local SHA-256 |
| --- | --- | --- | --- | ---: | --- | --- | --- |
| `README.txt` | Yes | Yes | Yes | 2,235 | 2.18 KiB | `68c0b098a0dce45d7508a6a3e12a55ca` | `e8c2df7a15463249b9712c76fe88f012f62b88de01a9570b8f5bef1fd22b0b73` |
| `userid-profile.tsv` | Yes | Yes | Yes | 37,842 | 36.96 KiB | `c53608b6b445db201098c1489ea497df` | `b1a739ee14c1974d54a9073a1a37955bcfc9be31f29063ad8303de5c40d58fa3` |
| `userid-timestamp-artid-artname-traid-traname.tsv` | Yes | Yes | Yes | 2,529,193,595 | 2.36 GiB | `64747b21563e3d2aa95751e0ddc46b68` | `529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a` |

The SHA-256 values are **local baselines for future integrity checks**. The
publisher did not provide trusted SHA-256 references, so no SHA-256 authenticity
claim is made.

### Event-count and structural verification

Counting convention:

- A *physical record* is one line yielded by bounded binary iteration, including
  a final record without a trailing newline.
- Line endings (`\r` and `\n`) are stripped only for field counting.
- A *blank record* contains no non-whitespace bytes after line endings are removed.
- A structurally valid event is a nonblank record with exactly six tab-separated
  fields. This does **not** establish semantic correctness.
- Unique users were counted as distinct first-field byte values among the
  six-field records; only 992 such values were retained in memory.

Full-file results:

| Measure | Result |
| --- | ---: |
| Total physical records | 19,150,868 |
| Blank records | 0 |
| Valid six-field records | 19,150,868 |
| Records with fewer than six fields | 0 |
| Records with more than six fields | 0 |
| Sum of categories | 19,150,868 |
| Accounting invariant | PASS |
| Unique user IDs | 992 |

The accounting invariant is:

```text
19,150,868 = 0 + 19,150,868 + 0 + 0
```

Independent cross-checks:

- `md5sum` and `sha256sum` produced the same digests as the Python verifier.
- `wc -l` reported `19,150,868`.
- The final byte of the events file is `0x0A` (`\n`), so `wc -l` and the physical
  record count agree; there is no unterminated final record.

### Bounded sample-level observations

These are **sample-only** observations from the first 10,000 physical event
records, not full-dataset statistics:

| Observation | Result |
| --- | --- |
| Records examined | 10,000 |
| Structurally valid six-field records | 10,000 |
| Strict UTF-8 decode failures | 0 |
| Timestamps checked | 10,000 |
| Timestamps matching `YYYY-MM-DDTHH:MM:SSZ` and parsed successfully | 10,000 |
| Timestamp parse failures | 0 |
| Blank `artist_mbid` fields | 858 |
| Blank `track_mbid` fields | 2,871 |
| Records with possible mojibake markers | 3 |
| Bounded marker line numbers | 2,076; 2,090; 2,216 |

No encoding repair, imputation or filtering was performed. Three valid-UTF-8
records contained common mojibake markers (for example replacement characters or
common mis-decoding sequences); this is an observation to investigate in Step 2.5.

### Profile file inspection

- File exists, is regular, readable and has 37,842 bytes.
- Publisher MD5 matches exactly.
- Local SHA-256: `b1a739ee14c1974d54a9073a1a37955bcfc9be31f29063ad8303de5c40d58fa3`.
- 993 physical five-field records: one header plus 992 data records.
- Header detected: `#id`, `gender`, `age`, `country`, `registered`.
- No nonblank profile record had a field count other than five.
- Individual demographic records were neither displayed nor copied into reports.
- Demographic fields are not included in the recommendation feature plan.

## 4. Verification warnings and limitations

| Warning | Meaning |
| --- | --- |
| README MD5 has no publisher reference | Its digest is a local fingerprint only, not an authenticity proof |
| 3 sample records with possible mojibake markers | Sample-level text-encoding observation; no repair attempted |

Full-dataset missing MBID counts, timestamp range and distribution, duplicate
candidates, encoding scope and artist/track uniqueness were subsequently measured
in **Step 2.5** (section 7). Information still outside this project's scope:

- MusicBrainz ID existence resolution and metadata coverage were measured in
  Step 2.6; Step 2.5 checked only syntactic UUID shape.
- Archive checksum: no local archive was available.
- Demographic analysis: individual profile records are not exposed or used.

## 5. Exploration status and remaining work

- **Step 2.4 (complete):** bounded random-sample exploration notebook, described in
  section 6 and in `docs/dataset_exploration_summary.md`. It used one 100,000-event
  uniform sample and published no raw records.
- **Step 2.5 (complete):** comprehensive read-only data quality audit of all
  19,150,868 events: full missing-value rates, duplicate-event candidates, full
  timestamp range, full encoding scope, syntactic MBID validity, identity
  consistency and resource measurements. Described in section 7 and in
  `docs/dataset_quality_report.md`.
- No cleaning, deduplication, repair, imputation, filtering, splitting, Parquet
  conversion or model work has been performed. A separate read-only MusicBrainz
  metadata pilot was completed in Step 2.6 (section 8).

The original raw dataset remains intact and is ready for a separately approved
preprocessing step, not for training.

## 6. Step 2.4 — dataset exploration (sample-level)

Exploration date: **1 December 2026**
Report timestamp: `2026-12-01T05:27:41Z`
Helper version: `1.0.0`
Git revision: `6dabf7c`
Overall exploration status: **PASS** (12/12 internal checks)

The exploration drew a **single reproducible uniform random sample of 100,000
events** from the verified 19,150,868 physical records, in one streaming pass. It
did **not** modify, sample-persist, clean, deduplicate, impute, repair encoding,
filter, convert, split, enrich or train anything.

| Sampling measure | Result |
| --- | ---: |
| Requested / selected / analyzable records | 100,000 / 100,000 / 100,000 |
| Decode failures / malformed / excluded | 0 / 0 / 0 |
| Observed full-file records | 19,150,868 |
| Sample fingerprint (SHA-256) | `dc4351758234ebcf4321c8ed64302b5c1e3b27d4d3387b49afb4b184f191d14d` |

### Sample-level observations (not full-dataset statistics)

| Observation | Result |
| --- | ---: |
| Distinct sampled listeners | 958 |
| Distinct exact artist-name strings | 19,905 |
| Distinct nonblank artist MBIDs | 17,463 |
| Distinct nonblank track MBIDs | 62,301 |
| Distinct provisional `(artist, track)` items | 72,879 |
| Events per user — median / mean / max | 63.5 / 104.38 / 927 |
| Top 10% of items — share of eligible events | 27.374% |
| Blank `artist_mbid` (rate) | 3,183 (3.183%) |
| Blank `track_mbid` (rate) | 11,338 (11.338%) |
| Possible mojibake values in sampled text | 9 |
| Earliest / latest valid timestamp (UTC) | 2005-02-14 / 2009-06-19 |
| Distinct observed user–item pairs | 94,533 |
| Matrix density / sparsity | 0.001354 / 0.998646 |

The sampled events extend to **19 June 2009**, later than the README's "till May,
5th 2009" statement; the documented end date is therefore approximate. This is a
provenance observation, not a correction of the raw data.

These are sample-level values only. The corresponding **full-dataset** rates,
ranges, duplicate candidates, MBID validity and identity consistency were measured
in Step 2.5 (section 7). The provisional `(artist_name, track_name)` key is **not**
a permanent identity. The full sample-level evidence and all 13 figures are
described in `docs/dataset_exploration_summary.md`; the JSON report is the
Git-ignored `artifacts/metrics/dataset_exploration.json`.

## 7. Step 2.5 — full-dataset quality audit

Audit date: **1 December 2026**
Report timestamp: `2026-12-01T10:19:26Z`
Git revision: `6dabf7c`
Overall audit status: **PASS** (13/13 internal checks)
Environment: WSL 2 Ubuntu, Python 3.14.4, NumPy 2.5.5

The audit helper `ml/data_collection/audit_dataset.py` performed **one streaming
pass over all 19,150,868 published records** using ten preallocated numeric
buffers (eight `int64` hash buffers plus two `int32` line buffers) and bounded
dictionaries. Counts are explicitly classified as exact or hash-based in the JSON;
duplicate candidates were confirmed by byte-level re-reads of only the candidate
lines. It opened raw files read-only and wrote no sample or processed dataset. An
independent SHA-256 pass confirmed the Step 2.3 baseline
`529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a`.

| Full-dataset measure | Result |
| --- | ---: |
| Total physical / valid six-field records | 19,150,868 / 19,150,868 |
| Blank / decode failures / malformed | 0 / 0 / 0 |
| Blank `artist_mbid` (rate) | 602,166 (3.1443%) |
| Blank `track_mbid` (rate) | 2,168,588 (11.3237%) |
| Invalid-format MBIDs | 0 |
| Valid timestamps / invalid / blank | 19,150,868 / 0 / 0 |
| Observed timestamp range (UTC) | `2005-02-14T00:00:07Z` .. `2013-09-29T18:32:04Z` |
| Events after documented end (2009-05-05 EOD) | 153,473 |
| Possible-mojibake / control-char / replacement records | 3,693 / 1,526 / 80 |
| Confirmed exact duplicate records / repeated U-I-T candidates | 1 / 2 |
| Distinct users (published: 992) | 992 |
| Distinct provisional items / observed user–item pairs | 1,500,661 / 4,618,291 |
| Matrix density / sparsity | 0.0031023 (0.3102%) / 0.9968977 (99.6898%) |
| Top 10% of items — share of events | 71.1604% |
| Elapsed / peak RSS | 343.837 s / 2,700,412 KB |
| Hash-collision upper bound / Poisson context | 9.94 × 10⁻⁶ / 9.94 × 10⁻⁶ |

The collision upper bound assumes independent uniform 64-bit hashes; it is a
model-based estimate, not a cryptographic guarantee. Hash-based counts are exact
for the stored values, while direct counters and bounded dictionaries are exact
for the original values.

The README's "till May, 5th 2009" statement is **approximate**: continuous coverage
runs through June 2009 (55,597 events) and two isolated records occur in August 2010
and September 2013. The observed maximum is the defensible fact. Full evidence,
the 18-section notebook, 12 figures and all limitations are documented in
`docs/dataset_quality_report.md`. Generated JSON and figures are Git-ignored:
`artifacts/metrics/dataset_quality_audit.json` and
`artifacts/figures/quality_audit/`. No raw file was cleaned, deduplicated,
repaired, imputed, filtered, split or re-exported.

## 8. Step 2.6 — MusicBrainz metadata pilot

Pilot date: **1 December 2026**
Live timestamp: `2026-12-01T10:40:31.217486Z`
Final-verification replay: `2026-12-02T05:14:22.712356Z`
Overall status: **PASS** (16/16 internal checks)
Environment: WSL 2 Ubuntu, Python 3.14.4, Linux venv

A compliant, cache-aware client sampled 300 distinct nonblank recording MBIDs
(100 each from popular, medium and long-tail strata, seed 42) and 30 distinct
blank-MBID artist–track pairs. The live run recorded 426 attempts and at least 467 wire requests
with 96.0 s of bounded retry waits. It found 299/300 recordings; among found,
title and artist coverage were 100%, duration 98.996656%, genres 66.889632% and
tags 68.896321%. Coverage was reported separately for each stratum and expanded
with design-based population weights: lookup success was 99.91%, genres 46.12%
and tags 49.09% of the 961,416-MBID pool. The searches classified 6 pairs as
high-confidence candidates, 5 as ambiguous and 19 as unmatched, with no permanent
MBID assignment; these are advisory candidates, not verified identities.

The final replay reused 329 cached responses and made one network request for the
intentionally uncached `not_found` case, with no retry wait. The raw SHA-256 remained
`529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a`; the
configured contact was never displayed or written to an artifact. Full evidence
is in `docs/musicbrainz_metadata_report.md`,
`artifacts/metrics/metadata_pilot.json` and
`notebooks/03_musicbrainz_metadata_pilot.ipynb`. No raw data was modified,
cleaned or split, and no model was trained.

## 9. Step 2.7 final inventory

The owner approved the Step 2.6 pilot. On 1 December 2026 the events TSV, profile TSV and raw README again matched all three SHA-256 baselines in section 3. Historical measurements above retain their original step and scope. The [final report](phase2_final_report.md) distinguishes direct counts, hash-based cardinalities and pilot estimates. The [preprocessing policy](preprocessing_policy.md) records the proposed disposition of each quality issue.

## Step 3.2 · Derived event inventory

On 2 December 2026 the validated cleaning run produced 19,150,865 retained events, two isolated-timestamp records and one redundant copy. All 19,150,868 physical source lines are represented exactly once. The three private Parquet files occupy 534,958,981 bytes. Resolve their current paths and checksums via `artifacts/metrics/data_cleaning.json`. Raw file hashes still match the original baselines. See the [cleaning report](data_cleaning_report.md).

## Step 3.3 · Derived song identity inventory

On 2 December 2026 the validated identity run retained all 19,150,865 cleaned events and published one identity-resolved Parquet of 954,311,795 bytes. Resolve its path and SHA-256 via `artifacts/metrics/song_identity.json`. Exact event accounting is 16,982,277 events keyed by a valid recording MBID and 2,168,588 by an artist–title fallback; both namespaces are separate. The derived catalog contains 961,416 MBID keys and 543,786 fallback keys (1,505,202 total), while ambiguous groups remain distinct and flagged: 2,295 artist names with multiple artist IDs, 131 artist IDs with multiple names and 4,518 artist–title pairs with multiple recording MBIDs. 489,021 events carry at least one new identity review flag. No event or original field was lost. See the [identity report](song_identity_report.md).

## Step 3.4 · Chronological split inventory

On 2 December 2026 the validated split run partitioned all 19,150,865 identity-resolved events into three Parquet files under `data/processed/splits/`, totaling 1,021,473,520 bytes. Resolve current generation paths, row counts and SHA-256 values via `artifacts/metrics/chronological_splitting.json`. Training ends at `2008-10-16T19:54:43Z` (15,320,692 rows); validation ends at `2009-02-02T16:02:03Z` (1,915,087 rows); testing runs later (1,915,086 rows). Achieved shares are 80.000000% / 10.000003% / 9.999997%; every event is retained and no source line or timestamp crosses partitions. Training-only eligibility defines 920 users and 1,267,416 items at support one. Cold-start cohorts are classified for validation and test without dropping interactions: validation has 1,563,976 warm, 63,411 cold-user, 256,964 cold-item and 30,736 both-cold events; test has 1,307,683, 158,638, 373,233 and 75,532 respectively. The outputs keep the `identity_resolved` schema; user/item index mappings are deferred to Step 3.5. See the [splitting report](chronological_splitting_report.md).
