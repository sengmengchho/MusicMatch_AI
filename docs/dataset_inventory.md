# Dataset inventory — Last.fm 1K

This file records what is known about the primary dataset. It deliberately separates
**publisher-reported information**, **previous audit findings** and **measurements
performed in Step 2.1**. Unverified items are marked as pending; no values are
invented.

## 1. Publisher-reported information

| Field | Value | Source |
| --- | --- | --- |
| Dataset name | Last.fm 1K (lastfm-dataset-1K) | Zenodo record / dataset README |
| Original author | Òscar Celma | Zenodo record, DOI 10.5281/zenodo.6090214 |
| Source URL | https://zenodo.org/records/6090214 | Project README §3.1 |
| DOI | 10.5281/zenodo.6090214 | Project README §17 |
| Approximate scale | ~19.15 million listening events from 992 users, ending 2009 | Project README §3.2 (publisher-oriented description) |
| Version / date in local README.txt | Version 1.0, March 2010; data collected until 5 May 2009 | `data/raw/lastfm-dataset-1K/README.txt` |

The archive `lastfm-dataset-1K.tar.gz` is the required download; the 360K
artist-only archive is not the primary source. No `.tar.gz` archive was observed
under `data/raw/` during Step 2.1 — only the extracted folder listed below.

## 2. Local files measured in Step 2.1

These sizes were read directly from the file system during Step 2.1. They are
measurements, not estimates.

| Local path | Bytes | MiB | Notes |
| --- | ---: | ---: | --- |
| `data/raw/lastfm-dataset-1K/userid-timestamp-artid-artname-traid-traname.tsv` | 2,529,193,595 | 2,412.03 | Raw listening events (~2.36 GiB) |
| `data/raw/lastfm-dataset-1K/userid-profile.tsv` | 37,842 | 36.96 | Historical listener profiles; not required for core recommendation |
| `data/raw/lastfm-dataset-1K/README.txt` | 2,235 | 2.18 | Publisher's format description |

The raw files are untracked and protected by `.gitignore`; they were not moved,
modified or re-downloaded.

## 3. Previous agent findings (not re-measured in Step 2.1)

| Finding | Detail | Status |
| --- | --- | --- |
| Event line count | 19,150,868 lines reported by an earlier read-only count | Previous finding; not re-measured here |
| Missing identifiers | Some track MusicBrainz IDs appear empty in the first rows inspected | Observed, percentage not measured |
| Text encoding | Some artist names displayed as mojibake in a small preview | Observed, full audit pending |
| Environment | Default Python 3.14.5 pandas import is blocked by Windows Application Control; Python 3.12 environment is incomplete; `implicit` is not installed | Previous finding; environment setup is a later step |

These observations guide the audit plan but must be confirmed by the full data
quality audit before being reported as dataset statistics.

## 4. Expected raw event schema

Six tab-separated columns, in this order:

| # | Column | Meaning |
| --- | --- | --- |
| 1 | `user_id` | Historical listener identifier |
| 2 | `timestamp` | UTC event time (ISO-8601 `Z` in the local file) |
| 3 | `artist_mbid` | MusicBrainz artist ID (nullable) |
| 4 | `artist_name` | Artist display name |
| 5 | `track_mbid` | MusicBrainz recording ID (nullable) |
| 6 | `track_name` | Song display name |

Each row is one observed play, not a rating. Repeated plays are signal; an
unobserved play is not a dislike. `userid-profile.tsv` is not part of the core
recommendation input and demographic fields should not be ingested without a
justified research question.

## 5. Usage and attribution obligations

- Credit the original dataset: Òscar Celma, *Last.fm Music Recommendation Dataset*, DOI 10.5281/zenodo.6090214, and credit Last.fm.
- Read the Zenodo record and Last.fm terms before publishing derived data or trained artifacts.
- Do not assume commercial use or redistribution is allowed.
- Keep raw files private and out of Git; derived, licensed artifacts require separate review.
- MusicBrainz enrichment must respect the API rate limit, User-Agent policy and field-level licenses.

## 6. Verification status

| Check | Status |
| --- | --- |
| Local file presence and byte sizes | Measured in Step 2.1 |
| Archive checksum | Pending — no checksum value has been obtained or verified |
| Full line count | Previously reported as 19,150,868; not re-measured in Step 2.1 |
| Timestamp range / chronological cutoffs | Pending full audit |
| Missing MBID count and percentage | Pending full audit |
| Duplicate event candidates | Pending full audit |
| Text encoding / mojibake scope | Pending full audit |
| MusicBrainz match and genre/tag coverage experiment | Pending |
| Metadata freshness relative to the historical test period | Pending disclosure in evaluation report |

No timestamp range, missing-value percentage or metadata coverage is claimed
here because those values have not been measured.
