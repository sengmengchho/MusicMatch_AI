# Metadata strategy

**Decision for sign-off.** Use the original artist and track names as baseline content for every eligible recording. Both fields were present on all 19,150,868 audited events. Add cached MusicBrainz genres and tags where available. A missing tag means unknown. Keep the recording eligible and report feature coverage by popularity and source.

## What the pilot supports

| Recording stratum | Lookups | Found | With genres | With tags |
| --- | ---: | ---: | ---: | ---: |
| Popular, top 1% | 100 | 100 | 94 | 94 |
| Medium, next 9% | 100 | 99 | 62 | 65 |
| Long tail, remaining 90% | 100 | 100 | 44 | 47 |

Among 299 found recordings, 200 had genres and 206 had tags. Giving each stratum its catalog population weight yields estimated **46.12% genre** and **49.09% tag** coverage across 961,416 distinct nonblank recording IDs. These estimates exclude name-only tracks. The long tail dominates the population and contributes just 100 observations. Of 30 missing-ID searches, six yielded high-confidence candidates, five were ambiguous and 19 unmatched. None supplies a verified identity. [Pilot evidence](musicbrainz_metadata_report.md)

## Collection, features and provenance

- Start Step 3.6 offline with the existing cache. Join on a validated recording ID. Keep source/requested MBID, response MBID, cache/snapshot version, retrieval time when known, field source and license. Preserve unverified search results separately.
- Prepare namespaced artist-name and track-title features. For optional genres/tags, preserve original labels and counts, record missingness and compare names-only versus names-plus-metadata on validation. Fit vocabulary and weights only on the training catalog. Use training popularity when input has no usable signal.
- If coverage justifies more collection, propose a capped batch of uncached training-catalog IDs. Select by training listeners plus a distinct long-tail sample, log the selection probabilities or rules, and report gains by stratum. The owner approves the budget and stopping rule first. A versioned database dump is an alternative for a much larger approved scope.
- At the 1.1-second project interval, one request per distinct MBID takes about 12.24 days. The historical lookup workload implies roughly 1.35 million wire requests, **17.14 days** before extra waits, and about 2.19 GB of JSON before filesystem overhead. Retries and redirect chains may increase that budget. The original 426 recorded attempts across lookups and searches correspond to at least 467 wire requests. They do not establish an exact historical wire count.
- Today's metadata may postdate listening events. Label results using this snapshot as retrospective. A strict historical benchmark must omit later enrichment unless a contemporaneous source establishes availability. Keep the names-only, training-derived benchmark available for comparison.

## Conditions before any future collection

Recheck the official field/table licenses, API rules and attribution at collection time. MusicBrainz distinguishes core CC0 data from supplementary CC BY-NC-SA 3.0 data. Record terms for the exact fields used, credit MusicBrainz, and review share-alike obligations before distributing derived material. Preserve Last.fm's independent non-commercial restrictions and attribution. [MusicBrainz data license](https://musicbrainz.org/doc/About/Data_License) · [Dataset inventory](dataset_inventory.md)

Use the approved contact from the private environment. The public service's default limit is an average of one request per second per IP. Use a shared limit across processes, the project's 1.1-second interval and bounded retry/backoff. Count and throttle each outgoing hop, including redirects and retries; cache hits consume zero wire requests. Verify with mocked requests before collection and log aggregate counters without revealing contacts. [MusicBrainz rate limits](https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting)
