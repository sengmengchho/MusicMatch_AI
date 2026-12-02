# Phase 2 final review

**1 December 2026 · Ready for final owner approval.** Step 2.6 was approved in the owner's Step 2.7 authorization. The dataset, its limitations and a feasible metadata strategy are documented. Phase 3 requires a separate decision.

## Work and approval record

| Step | Outcome and evidence |
| --- | --- |
| 2.1 · Repository and scope | Project structure, data handling and provenance recorded. Owner approval is recorded in the [development log](development_log.md). |
| 2.2 · Environment | Owner approved the Linux recovery path. WSL Ubuntu, Python 3.14.4 and the existing project venv passed validation. See [environment setup](environment_setup.md), environment notebook 00, platform locks and environment tests. |
| 2.3 · Source verification | Owner approved the verification step before exploration. Both publisher TSV MD5s matched, and local SHA-256 baselines cover all three raw files. See [inventory](dataset_inventory.md), verifier and verification JSON. |
| 2.4 · Sample exploration | Authorized exploration produced 100,000 valid seeded sample rows, 13 figures and an independently reproduced sample fingerprint. Notebook 01 and the [exploration summary](dataset_exploration_summary.md) contain sample-level results. |
| 2.5 · Full audit | Full-file counters, hash-based cardinalities and byte-level duplicate confirmation are recorded in notebook 02 and the [quality report](dataset_quality_report.md). The owner's conditional approval required the hash-counting clarification; the corrected audit documents it. |
| 2.6 · Metadata pilot | Owner explicitly approved the corrected 300-lookup, 30-search pilot. Notebook 03 and the [pilot report](musicbrainz_metadata_report.md) reconcile live and replay evidence. |
| 2.7 · Final review | Consolidated the evidence, defined policies and prepared eight gated steps. Technical validation is complete. Final Phase 2 sign-off belongs to the owner. |

## Dataset findings

| Basis | Result and implication |
| --- | --- |
| Direct counts | 19,150,868 listening events, 992 users, 174,091 artist names and 107,397 nonblank artist IDs. All rows decoded as UTF-8 with six fields. User, timestamp, artist name and track name are present throughout. |
| Missing IDs | 602,166 artist IDs (3.1443%) and 2,168,588 recording IDs (11.3237%) are empty. All nonblank IDs passed UUID syntax checks. Missing IDs therefore need a viable name-based path. |
| Catalog and sparsity | The audit's 64-bit hash counts yield 961,416 distinct nonblank recording IDs, 1,500,661 provisional artist/title pairs and 4,618,291 observed user–item pairs. The separate pilot scan also counted 961,416 ID strings directly. Provisional matrix density is 0.3102323% and sparsity 99.6897677%. The hash collision bound for the largest audited set is about 9.94 × 10⁻⁶ under the stated uniform-hash assumption. |
| Identity and repeat plays | 4,517 provisional items map to multiple recording IDs. Original-byte checks confirmed one redundant copy and two repeated user/item/time groups. The second group differs in recording ID. Repeated listening provides useful interaction strength. |
| Text | 3,693 rows triggered a possible-mojibake heuristic, 80 contained a replacement character and 1,526 contained controls. These flags can overlap. They do not establish that every flagged name needs repair. |
| UTC coverage | Observed minimum 2005-02-14 00:00:07 UTC and maximum 2013-09-29 18:32:04 UTC. Of 153,473 events beyond the publisher's 5 May 2009 endpoint, 153,471 fall in the continuous May–June period, and two are isolated in 2010 and 2013. |
| Estimated enrichment | The pilot found 299/300 recordings. Population-weighted genre coverage is 46.12% and tag coverage 49.09% among distinct nonblank recording IDs. The underlying counts are sample measurements. Percentages for the whole catalog are estimates. |

## Proposed decisions

Preserve originals and source-line provenance. Prefer recording IDs and retain structured provisional keys where IDs are missing. Remove a byte-confirmed redundant copy from the derived modeling view, retain genuine plays, and quarantine the two isolated late events for the primary experiment. Keep a names-only baseline and use cached genres and tags as optional evidence. [Preprocessing policy](preprocessing_policy.md) · [Metadata strategy](metadata_strategy.md)

Use global chronological boundaries at cumulative 80% and 90% of eligible events, keep equal timestamps together, and derive mappings and filters from training. Validate on the middle period, freeze choices, then evaluate the final period once. Publish reachability and cold-start counts alongside discovery metrics. The [Phase 3 roadmap](phase3_roadmap.md) gives dependencies, deliverables, acceptance tests, resource budgets and eight separate approval gates.

## Validation and reproducibility

- In the existing WSL venv, the full unit suite passed **130 tests**. Ruff, pip dependency consistency, environment imports and Git whitespace checks passed.
- Independently rehashed the events TSV, profile TSV and raw README. All three SHA-256 values matched the local baselines recorded in the inventory. Publisher MD5 evidence comes from Step 2.3.
- Reviewed all four saved notebooks and six metrics JSON files, including the independent exploration fingerprint and historical metadata replay. Exploration, full audit and each metadata report have 12, 13 and 16 passing internal checks respectively. The three analysis notebooks contain 36, 28 and 16 executed code cells. At this review the pilot notebook contained 21 passing agreement assertions; the 2 December Step 2.6 final verification later rebuilt it to 39 cells (18 code), 30/30 assertions and 11 figures, with 156 tests passing overall.
- Notebook 00 initially contained a stale Windows NumPy failure. Reran its eight existing code cells in the approved kernel; all eight completed. Aligned the saved kernel selections in notebooks 00 and 01 with the WSL setup. The full-file audit and the historical metadata pilot were reviewed using their existing reports.
- Verified Git exclusions for raw inputs, private environment, cache and generated metrics/figures, and the absence of tracked private files in these paths. The corrections and planning work remain local. No metadata API requests were made during this review.

## Repository handoff

| Location | Current contents |
| --- | --- |
| Repository root, scripts/ | README, Python configuration, environment locks and checker |
| ml/data_collection/ | Dataset verifier, exploration helpers, full audit, MusicBrainz client and pilot |
| notebooks/, docs/, tests/unit/ | Four evidence notebooks, historical and final reports, and six unit-test modules |
| data/, artifacts/ | Private raw inputs and cache, ignored metrics and figures, reserved processed/mapping/matrix paths |
| ml/preprocessing/, ml/evaluation/, packages/recommender/ | Reserved for later work |

**Owner decision.** Review the provisional-identity policy, duplicate and timestamp handling, warm/cold eligibility, and the budget for offline-first content. Approve Phase 2 and explicitly authorize Step 3.1 if these defaults are acceptable. No chronological cutoffs, processed files, fitted features or model scores were produced in Step 2.7.
