# MusicMatch AI — MusicBrainz Metadata Pilot (Step 2.6)

**Phase 2, Step 2.6 — MusicBrainz Metadata Pilot**

| Property | Value |
| --- | --- |
| Final verification date | 2 December 2026 |
| Live pilot timestamp | `2026-12-01T10:40:31.217486Z` |
| Current report timestamp | `2026-12-02T05:14:22.712356Z` |
| Git revision | `6dabf7c` (branch `meng`) |
| Environment | WSL 2 Ubuntu 26.04 LTS, Python 3.14.4, Linux venv |
| Overall status | **PASS** (16/16 internal checks) |
| Machine-readable report | `artifacts/metrics/metadata_pilot.json` (Git-ignored) |
| Supporting replay | `artifacts/metrics/metadata_pilot_cachecheck.json` (Git-ignored) |
| Notebook | `notebooks/03_musicbrainz_metadata_pilot.ipynb` |
| Recording collector | `ml/data_collection/musicbrainz_client.py` |
| Pilot sampler / reporter | `ml/data_collection/metadata_pilot.py` |
| Tests | 156 total; 31 MusicBrainz/pilot tests |
| Figures | `artifacts/figures/metadata_pilot/` (11 PNG, Git-ignored) |

This report documents a **read-only, non-commercial** MusicBrainz metadata pilot
against 300 distinct recording MBIDs and 30 distinct blank-MBID artist–track pairs
from the Last.fm 1K dataset. No raw file was modified, no dependency was installed,
no model was trained, and no contact detail was displayed or written to an
artifact. The final verification reused cached metadata; the only network request
in the current replay was the intentionally uncached 404 response.

---

## 1. Objective and final-verification decision

The objective was to decide whether free MusicBrainz metadata is informative
enough to support later content-based and hybrid recommendation features. The
pilot measured lookup success, field coverage, population-weighted coverage by
popularity stratum, conservative blank-MBID search candidates and request costs.

**Decision:** MusicBrainz metadata is useful but incomplete. It is suitable as a
**supplementary signal**, not as the sole recommendation source. Collaborative
signals and explicit cold-start fallbacks remain necessary.

Final verification corrected five reporting and implementation issues:

1. lookup, genre and tag coverage are now reported separately for each stratum;
2. population-weighted estimates use the known 1% / 9% / 90% strata sizes;
3. request, retry, redirect, search and cache accounting is reconciled;
4. full-catalog time, storage and alternative strategies are documented;
5. blank-MBID matches are described as **high-confidence candidates**, not
   independently verified identities.

The client was also corrected so the throttle applies to **every actual HTTP
request, including each redirect hop**.

---

## 2. Corrected Step 2.5 evidence carried forward

The Step 2.5 hash-counting clarification was completed before this pilot. The
final audit report is `2026-12-01T10:19:26Z`, overall `PASS`, 13/13 checks.

- Exact counts come from direct counters or bounded dictionaries/sets.
- Hash-based counts are exact for stored 64-bit values, not unconditionally exact
  for original values.
- The collision figure is the union-bound upper bound `n(n - 1) / 2**65`; for the
  largest set it is `9.94093387258674e-06`. The Poisson context value is
  `9.940884461667342e-06`.
- Duplicate candidates are located **before** in-place sorting and confirmed by
  byte-level re-reads of only candidate line numbers.
- Confirmed findings: 19,150,868 records; 1 exact duplicate record; 2 repeated
  user–item–timestamp candidates, one byte-identical and one differing only in
  `track_mbid`; 602,166 blank `artist_mbid` (3.1443%); 2,168,588 blank
  `track_mbid` (11.3237%); 0 invalid UUIDs; density
  `0.0031023230977936154`.
- A regression test with interleaved records prevents the sort/confirmation bug
  from recurring.

Step 2.5 established syntax and missingness; **Step 2.6 tested actual existence
and metadata coverage**.

---

## 3. Scope and exclusions

Performed:

- one read-only streaming pass to count MBIDs and blank-MBID pairs;
- stratified sampling of 300 distinct nonblank recording MBIDs with seed 42;
- search of 30 distinct artist–track pairs whose original `track_mbid` was blank;
- live MusicBrainz lookups and searches through a throttled, cached client;
- per-stratum and population-weighted coverage reporting;
- conservative result classification and explicit coverage denominators;
- request, retry, redirect, search and cache reconciliation;
- full-catalog planning estimates and alternative-strategy review;
- mocked tests for missing metadata, redirects, rate limiting, retries, caching,
  ambiguous matches, cache-on-replay behaviour and network failures;
- a fresh notebook execution with JSON-agreement assertions.

Not performed:

- no raw-data cleaning, deduplication, imputation, filtering or splitting;
- no permanent MBID assignment to a provisional pair;
- no listener identifier or history in reports or figures;
- no preprocessing, feature-matrix construction, model training or evaluation;
- no dependency installation, commit or push.

---

## 4. Secure configuration and contact handling

`MUSICBRAINZ_USER_AGENT` was loaded from the local Git-ignored `.env` file. The
client validates that the value starts with `MusicMatchAI/`, contains a contact,
is not a placeholder and is no longer than 200 characters.

The value is used only as an HTTP header and as an in-memory secrecy check before
writing JSON. It is not printed, logged, persisted in the notebook, or included
in any generated report. The report records only
`"user_agent_source": "local .env (value not emitted)"`, `"user_agent_valid": true`
and `"contact_disclosed": false`. `.env.example` still contains only placeholder
guidance.

---

## 5. Legal basis and attribution

The MusicBrainz Web Service permits free non-commercial use and currently needs
no API key, but requires a meaningful User-Agent. Core database data is CC0;
supplementary data such as tags and genres is CC BY-NC-SA 3.0. This pilot is
non-commercial and credits MusicBrainz. The exact attribution is embedded in
`artifacts/metrics/metadata_pilot.json` and displayed by the notebook.

Metadata reflects current MusicBrainz data, not necessarily data available at
the historical listening time. A strict temporal evaluation would need a
time-aware metadata snapshot, which was not collected.

---

## 6. Responsible API behaviour and redirect correction

The reusable client implements:

- JSON-only requests (`fmt=json` plus `Accept: application/json`);
- minimum 1.1 s between actual HTTP requests, stricter than 1 req/s;
- connect/read timeouts of 5 s / 15 s;
- bounded four-attempt retries with exponential backoff capped at 30 s;
- explicit `Retry-After` support for seconds and HTTP-date values;
- manual, bounded redirect handling with one throttle per hop;
- per-request redirect counts and wire-request accounting;
- persistent content-addressed caching under the Git-ignored
  `data/metadata/musicbrainz_pilot/cache/` directory;
- no caching of 404 or failure responses;
- separate counters for wire requests, logical attempts, retries, cache hits and
  retry wait time.

The live pilot used an earlier client that auto-followed redirects inside
`requests` and throttled only each logical attempt. It recorded 426 attempts and
41 redirected lookups, but did not count redirect hops separately. The known
minimum is therefore **467 wire requests** (426 + 41), not an exact legacy count.

The corrected client now passes every hop through the throttle before sending.
Mocked tests verify that a redirect produces two wire requests, two throttle
calls and two network counters, and that replaying the cached result makes zero
network requests.

---

## 7. Raw-data protection

The event file SHA-256 was measured before collection and matched the Step 2.3
baseline:

```text
529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a
```

The report records 19,150,868 physical and valid records, 0 malformed records,
16,982,280 nonblank `track_mbid` events and 2,168,588 blank `track_mbid` events.
The collector opened the TSV read-only and retained only aggregate counts, MBIDs
and non-listener artist/track names. No user identifier appears in the JSON,
notebook outputs or figures.

---

## 8. Sampling method and denominators

One streaming pass counted 961,416 distinct nonblank track MBIDs and 543,791
distinct qualifying blank-MBID `(artist_name, track_name)` pairs.

MBIDs were ranked by event count with MBID as a deterministic tie-break, then
split into:

| Stratum | Definition | Population denominator | Sample |
| --- | --- | ---: | ---: |
| `popular` | top 1% by event count | 9,615 | 100 |
| `medium` | next 9% by event count | 86,528 | 100 |
| `long_tail` | remaining 90% by event count | 865,273 | 100 |

`random.Random(42)` drew 100 MBIDs without replacement from each stratum. The
30 blank-MBID pairs were sampled separately with the same seed. All 300 sampled
MBIDs and all 30 pairs are distinct. The method, pool sizes and denominators are
stored in the JSON report.

---

## 9. Lookup outcomes

| Outcome | Count | Percent of 300 |
| --- | ---: | ---: |
| `found` | 299 | 99.666667% |
| `not_found` | 1 | 0.333333% |
| `error` | 0 | 0.000000% |

The single `not_found` response is treated as a coverage observation. It is not
a dataset correction, not a fabricated metadata row and not a reason to alter
the raw identifier.

Lookup attempts were 222 one-attempt calls, 77 two-attempt calls and 1
three-attempt call. Search attempts were 17 one-attempt, 9 two-attempt and 4
three-attempt calls.

---

## 10. Coverage by popularity stratum and population weighting

Coverage is reported separately for each stratum. `% of found` uses only
recordings that resolved; `% of sample` uses all 100 requested MBIDs.

| Stratum | Found | Lookup | Genres (found) | Genres (sample) | Tags (found) | Tags (sample) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `popular` | 100 | 100.000000% | 94.000000% | 94.000000% | 94.000000% | 94.000000% |
| `medium` | 99 | 99.000000% | 62.626263% | 62.000000% | 65.656566% | 65.000000% |
| `long_tail` | 100 | 100.000000% | 44.000000% | 44.000000% | 47.000000% | 47.000000% |

Population-weighted estimates use the known stratum shares of the 961,416-MBID
pool:

| Estimate | Value |
| --- | ---: |
| Lookup success, weighted | 99.909999% |
| Genres, weighted, percent of pool | 46.120054% |
| Tags, weighted, percent of pool | 49.090052% |
| Genres, weighted, percent of found | 46.161600% |
| Tags, weighted, percent of found | 49.134273% |
| Estimated found recordings | 960,551 |
| Estimated recordings with genres | 443,406 |
| Estimated recordings with tags | 471,960 |

These are design-based estimates, not full-catalog counts. Each stratum has only
100 sampled MBIDs, so one `not_found` or missing-field case can move a stratum
rate by roughly one percentage point. The medium stratum contains the single
`not_found`, making the weighted lookup estimate especially sensitive. Weights
use distinct-MBID shares, not listening-event shares, and the metadata reflects
the current MusicBrainz snapshot rather than the historical listening period.

---

## 11. Overall field and content evidence

| Field | Count of 299 found | Percent of found | Percent of all 300 requested |
| --- | ---: | ---: | ---: |
| Title | 299 | 100.000000% | 99.666667% |
| Artist credit | 299 | 100.000000% | 99.666667% |
| Duration | 296 | 98.996656% | 98.666667% |
| Genres | 200 | 66.889632% | 66.666667% |
| Tags | 206 | 68.896321% | 68.666667% |

Missing-field counts were: genres 99, tags 93, duration 3 and recording 1. Null
or zero duration is absent; empty genre/tag lists are absent. No value was
imputed.

Among 296 observed durations, the minimum was 50.1 s, median 233.8 s, mean
254.1 s and maximum 1,157.5 s. There were 211 distinct genre names and 410
distinct tag names. The most frequent genres were rock (134), alternative rock
(61), pop (58), electronic (58), indie rock (45), punk (29), pop rock (28) and
classic rock (20). There were 299 distinct credited artist names. Artist-level
genre was not fetched, so recording genres are not a complete style proxy.

---

## 12. Identifier redirects and separation

Original and resolved MBIDs are stored in separate fields. `resolved_track_mbid`
is populated only from the response payload; `original_track_mbid` always keeps
the raw value.

There were 41 lookups where the response MBID differed from the requested MBID
and 41 redirected lookups, split across strata as popular 17, medium 15 and
long-tail 9. The live client recorded a redirect flag, not an exact hop count, so
41 is the minimum number of redirect hops. These observations are reported,
never written back to the source file. On cache replay, redirect observations are
naturally zero because a cache hit has no new network redirect; metadata values
remain identical.

---

## 13. Blank-MBID search: high-confidence candidates

| Classification | Count | Percent of 30 |
| --- | ---: | ---: |
| `high_confidence_candidate` | 6 | 20.000000% |
| `ambiguous` | 5 | 16.666667% |
| `unmatched` | 19 | 63.333333% |
| `error` | 0 | 0.000000% |

A pair is a **high-confidence candidate** only when there is exactly one exact
title/artist candidate with score at least 80. This is advisory evidence, **not
an independently verified identity**. Multiple or weak exact candidates are
`ambiguous`; otherwise the result is `unmatched`. Every row keeps
`assigned_track_mbid = null`, so no provisional identity became permanent.
Candidate MBIDs are advisory evidence for later review only.

---

## 14. Request, retry, redirect and cache reconciliation

The live run made 300 lookup calls and 30 search calls. Reconciliation is:

```text
logical item calls:                 330  (300 lookups + 30 searches)
live lookup attempts:               379  (222 x 1 + 77 x 2 + 1 x 3)
live search attempts:                47  (17 x 1 + 9 x 2 + 4 x 3)
recorded HTTP attempts:             426
retries after first attempt:         96  (426 - 330)
redirected lookups:                   41
minimum redirect hops:                41
minimum wire HTTP requests:          467  (426 + 41)
legacy wire undercount:               41
live cache hits:                       0
live retry wait:                   96.0 s
```

The earlier live client did not throttle redirect hops separately, so 426 is a
logical-attempt count and 467 is a lower bound on actual wire requests. The
corrected client now throttles and counts every hop.

The final cache replay reused 329 successful cached responses and made **one**
network request for the intentionally uncached 404. It recorded zero retry
waits. An earlier replay made two network requests and accumulated 1.0 s of
retry wait: the same uncached 404 plus one bounded retry. No successful cached
metadata response was refetched in either replay.

After excluding generated timestamps, accounting fields, per-request flags and
the live-only redirect observation, substantive metadata payloads were identical.

---

## 15. Full-catalog time, storage and alternatives

Planning estimates expand the archived live pilot using the 1.1 s interval and
observed retry/redirect rates. They are not full-catalog measurements.

| Measure | Estimate |
| --- | ---: |
| Distinct track MBIDs | 961,416 |
| Ideal lookup requests | 961,416 |
| Ideal lookup days at 1.1 s | 12.24 |
| Observed wire requests per lookup | 1.556667 |
| Estimated wire requests for pool | 1,496,604 |
| Estimated wire days | 19.05 |
| Retry seconds per lookup | 0.32 |
| Estimated extra retry days | 3.56 |
| Estimated combined days | 22.61 |
| Optional blank-pair search ideal days | 6.92 |
| Measured cache bytes | 752,705 |
| Mean cache bytes per success | 2,281 |
| Estimated JSON cache storage | 2.19 GB |

The cache estimate extrapolates the measured average size of 330 cached JSON
responses to 961,416 MBIDs. It covers raw JSON cache files, not a normalised
feature table, and assumes similar response sizes.

Alternatives:

- **Selective enrichment.** Prioritise the popular and medium strata or items
  needed for evaluation. The top 10% contains 96,143 distinct MBIDs: about 1.22
  ideal days, or roughly 2.26 days using the observed redirect/retry overhead.
  This is attractive because genre coverage was 94% in the popular stratum but
  44% in the long tail.
- **Official MusicBrainz database dumps.** Download `mbdump.tar.bz2` plus
  `mbdump-derived.tar.bz2` and load them into PostgreSQL with MusicBrainz Server
  or `mbslave`. This avoids per-record Web Service throttling for bulk
  enrichment, supports replication, and has the same licence split: core data is
  CC0 and derived data including tags/genres is CC BY-NC-SA 3.0. It requires a
  local database, substantially more storage and more setup. Reference:
  <https://musicbrainz.org/doc/MusicBrainz_Database/Download>.
- **On-demand cache.** Enrich only MBIDs that reach a modelling or evaluation
  path and persist responses in the existing content-addressed cache.

---

## 16. Validation and reproducibility

The final report is `PASS` with **16/16 internal checks**. The notebook contains
39 cells (18 code) and was executed from a fresh `musicmatch-ai-linux` kernel:

- 18/18 code cells executed;
- 0 error outputs;
- 30/30 agreement assertions passed;
- output ends with `AGREEMENT: PASS — 30 assertions are consistent with metadata_pilot.json`;
- 11 figures were written to `artifacts/figures/metadata_pilot/`.

Validation gates:

```text
pytest tests/ -q: 156 passed, 1 known OpenBLAS warning
MusicBrainz/pilot tests: 31 passed (14 client + 17 pilot)
ruff check .: All checks passed!
raw SHA-256: unchanged from Step 2.3 baseline
report checks: 16/16 true
notebook: 18/18 code cells, 0 errors, 30/30 assertions
figures: 11 PNG
contact absent from report, notebook, docs, figures and cache: true
```

The notebook reads only the generated JSON. It makes no API request and does not
display the configured contact. Generated JSON, cache files and figures are
Git-ignored.

---

## 17. Limitations, next step and gate

Limitations:

- only 300 MBIDs and 30 blank-MBID pairs were sampled, not the full catalog;
- population-weighted values are estimates from 100 MBIDs per stratum;
- one MBID was not found in MusicBrainz;
- genres/tags are sparse and recording-level, not complete artist-level features;
- search matches are high-confidence candidates, not independently verified
  identities;
- current metadata may differ from metadata available during the historical
  listening period;
- live redirect accounting is a lower bound because the legacy client did not
  count hops; corrected code fixes this for future runs;
- no recommendation model was trained or evaluated.

Step 2.7 has **not** started. The raw dataset remains unmodified and no commit or
push was made. Waiting for your approval. I will not proceed to Step 2.7 until you approve.
