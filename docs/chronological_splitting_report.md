# Step 3.4 · Chronological splitting and leakage prevention

**2 December 2026 · Step 3.4 completed and validated; awaiting owner approval.** Steps 3.1, 3.2 and 3.3 are approved. This step partitioned all 19,150,865 identity-resolved events into one global UTC chronology: training through the 80% boundary timestamp, validation through the 90% boundary timestamp, and test after it. Every event is retained, every boundary timestamp stays whole, and all eligibility, support and cold-start decisions use training rows only. Step 3.5 — User–Item Mappings and Sparse Matrices — is **not authorized**.

## Input and preflight

- Identity input (approved Step 3.3 output): `data/interim/identity_resolved/1729d8a4c29e44b5834bd7097b30b466.parquet` — 954,311,795 bytes, SHA-256 `cbb913783de64a38fba765f9cfab21a8296054a38b1cee52fd8aaa79e1f5d696`, 19,150,865 rows; manifest `artifacts/metrics/song_identity.json`, created `2026-12-02T06:21:07.459290+00:00`, step `3.3`.
- Cleaned input integrity rechecked: `data/interim/cleaned/bb7e796334e94a47ae17e8833a624d81.parquet` — 534,946,708 bytes, SHA-256 `fbf7c5ee2de42206756dc5b5479ae5d56215c8e3d0394b3f86177ec4b204f2d1`, 19,150,865 rows.
- Raw baselines rechecked: events `529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a`, profile `b1a739ee14c1974d54a9073a1a37955bcfc9be31f29063ad8303de5c40d58fa3`, README `e8c2df7a15463249b9712c76fe88f012f62b88de01a9570b8f5bef1fd22b0b73`.
- Environment: WSL Ubuntu, Python 3.14.4, NumPy 2.5.5, pandas 3.0.6, PyArrow 26.0.1, SciPy 1.18.1, scikit-learn 1.9.1, implicit 0.7.3, Matplotlib 3.11.2. Free disk at preflight was about 128 GiB; 7.4 GiB RAM exposed to WSL.
- Test baseline before this step: 163 passing. No previous test was changed.

## Approved rule applied unchanged

The existing `phase2-approved-v1` policy and v1 configuration were used without modification:

- `split: global_utc_equal_times_together`, proportions `[0.8, 0.1, 0.1]`.
- Boundary order: distinct UTC timestamps sorted ascending, with their event counts. The first timestamp whose cumulative share reaches 80% ends training; the first later timestamp whose cumulative share reaches 90% ends validation.
- Intervals: training through T80 inclusive, validation after T80 through T90 inclusive, testing after T90. An entire boundary timestamp always stays in one partition.
- Minimum training support is one user event and one item event: a user or item enters the training catalog if it appears in at least one training row.
- Validation is for tuning only. Test is reserved for one frozen-model evaluation. Neither partition may influence mappings, popularity, vocabulary, support filters or fitted parameters.
- Full-dataset quality and ambiguity flags remain in the table for audit but are not predictive features.

The split stream is the eligible event table after cleaning and identity resolution, before support filtering or fitted features. Both identity namespaces are preserved: 16,982,277 recording-MBID events and 2,168,588 artist–title fallback events across the three partitions.

## How the split was built

Implementation: `ml/preprocessing/splitting.py`; tests: `tests/unit/test_chronological_splitting.py`; notebook: `notebooks/07_chronological_splitting.ipynb`.

1. **Boundary scan.** One checksum-verified pass reads only `timestamp_utc` and `source_line`. It validates strictly increasing source-line order, accumulates all timestamps, groups equal seconds, and selects the two inclusive UTC boundaries from cumulative counts. The identity table is ordered by physical source line rather than by time, so boundary selection orders distinct UTC seconds independently; rows inside each output keep their original source-line order. No row identities enter this decision.
2. **Training catalog.** A second bounded pass reads training rows only and builds exact user and item sets with support one. The scanned training row count must equal the planned training size; the item count must reconcile with the event total.
3. **Partition publication.** A third pass writes the three partitions in deterministic source-line order using the unchanged `identity_resolved` schema, Zstandard compression and Parquet page checksums. Cold-start categories are counted for validation and test against the training sets.
4. **Readback and atomically switched manifest.** Each output is reopened, schema-validated, logically hashed and counted. The sorted union of split source lines must equal the identity input's source lines exactly. Unique hidden temporary names are renamed only after all checks pass; the JSON manifest is written to a temporary name and switched last.
5. **Schema choice.** Outputs keep the `identity_resolved` schema and identify the partition by filename and manifest. `PROCESSED`'s `partition`, `user_index` and `item_index` fields are deliberately deferred to Step 3.5, because production index mappings are outside this authorization. No original field, identity key or provenance column was dropped or rewritten.

## Boundaries and achieved sizes

All boundaries are UTC, second-precision, and inclusive at the end of each earlier partition.

| Item | UTC timestamp | Epoch seconds |
| --- | --- | ---: |
| First event | 2005-02-14T00:00:07Z | 1108339207 |
| T80 — training ends | 2008-10-16T19:54:43Z | 1224186883 |
| T90 — validation ends | 2009-02-02T16:02:03Z | 1233590523 |
| Last event | 2009-06-19T21:31:16Z | 1245447076 |

The next validation event is six seconds after T80; the next test event is six seconds after T90. These are simply the next observed timestamps, not imposed gaps.

| Partition | Target share | Rows | Achieved share | Deviation (percentage points) |
| --- | ---: | ---: | ---: | ---: |
| training | 80% | 15,320,692 | 80.000000% | 0.00 |
| validation | 10% | 1,915,087 | 10.000003% | +2.61 × 10⁻⁶ |
| testing | 10% | 1,915,086 | 9.999997% | −2.61 × 10⁻⁶ |
| **Total** | **100%** | **19,150,865** | **100%** | — |

Target counts were 15,320,692 training rows and 17,235,779 through validation; both were met exactly. The total is odd and not divisible by ten, so the two 10% partitions necessarily differ by one event. Each boundary timestamp contained exactly one event, so no whole-timestamp inclusion moved extra rows across a cut. Actual shares are measured output, not restated targets.

## Accounting, chronology and provenance

- **Accounting:** 15,320,692 + 1,915,087 + 1,915,086 = **19,150,865**, equal to the identity input and to `split_row_sum`. Zero rows were dropped, duplicated or synthesized.
- **No overlap:** the sorted union of all split `source_line` values has 19,150,865 unique entries and equals the identity input's source lines exactly. Its SHA-256 is `b70c9f670ed2d4b9af80d80b3d01625bece8a1c64190e45883979ab1fadc0948`.
- **Strict chronology:** training maximum epoch 1224186883 < validation minimum 1224186889; validation maximum 1233590523 < test minimum 1233590529. No timestamp occurs on both sides of a boundary.
- **Deterministic order:** rows in each partition retain strictly increasing one-based source lines. Chunk-size and synthetic unsorted-input tests produce identical boundaries and outputs.
- **Provenance preserved:** every output row carries the original six fields, `source_sha256`, `source_line`, `policy_version`, `quality_flags`, `timestamp_utc`, `identity_namespace`, `recording_key`, `artist_key` and `title_key`.
- **Identity namespace events:** training 13,598,390 MBID + 1,722,302 fallback; validation 1,694,940 + 220,147; test 1,688,947 + 226,139. Totals remain 16,982,277 + 2,168,588 = 19,150,865.

### Published files

| Partition | Rows | Bytes | File SHA-256 |
| --- | ---: | ---: | --- |
| training | 15,320,692 | 760,404,888 | `7616702a1e3f475445d9cef0d527733b0767e014a2173ec6cf36999ee02e2b42` |
| validation | 1,915,087 | 130,848,165 | `a8a0ac0e8dae1fc90ac1b6a66b975c791418703a7c4d7b800c659f00d3327508` |
| testing | 1,915,086 | 130,220,467 | `039c5b39599c826939e743272a57a667add8970026ea584b9b4946b9d6ba6d6e` |

Resolve current generation paths through `artifacts/metrics/chronological_splitting.json`; unique filenames allow atomic manifest switching and prevent a mixed-generation read.

## Training-only catalog and cold start

The training catalog contains **920 users** (92.74% of all 992 observed users) and **1,267,416 items** (84.20% of all 1,505,202 namespace-separated identity keys), each supported by at least one training event. Every training item count reconciles with the training rows; there were 0 training events without an item key. Across the whole data, all 992 users and all 1,505,202 items appear somewhere; 72 users and 237,786 items never appear in training and are therefore cold in at least one held-out period. Of those items, 31,932 appear in both validation and test.

Cold-start categories are mutually exclusive and cover every held-out event. Nothing is filtered out.

| Partition | Warm | Cold user | Cold item | Both cold | Candidate eligible (warm + cold user) | Unreachable (cold item + both cold) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| validation | 1,563,976 (81.67%) | 63,411 (3.31%) | 256,964 (13.42%) | 30,736 (1.60%) | 1,627,387 (84.98%) | 287,700 (15.02%) |
| testing | 1,307,683 (68.28%) | 158,638 (8.28%) | 373,233 (19.49%) | 75,532 (3.94%) | 1,466,321 (76.57%) | 448,765 (23.43%) |

Definitions: `warm` = user and item both in the training catalog; `cold_user` = unknown training user, known training item; `cold_item` = known training user, unknown training item; `both_cold` = neither. A held-out event is **candidate eligible** only when its user exists in training, because only such a user has a model row and can receive a ranked list. It is **unreachable** when its recording has no training item index. These events remain in the evaluation files; later evaluation must report reachable targets, out-of-catalog targets and users without reachable targets separately.

Distinct-entity coverage:

| Partition | Distinct users | Seen in training | Unseen | Distinct items | Seen in training | Unseen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| training | 920 | 920 | 0 | 1,267,416 | 1,267,416 | 0 |
| validation | 745 | 706 | 39 | 439,342 | 320,307 | 119,035 |
| testing | 918 | 846 | 72 | 445,182 | 294,499 | 150,683 |

Entity overlap across periods is expected and is not leakage: the same listener or popular recording can occur in several time windows. The prohibited direction — future rows influencing training-derived objects — is prevented by construction and tested.

## Leakage prevention evidence

- Eligibility, support, cold-start classification and candidate reachability are computed from training rows only. The manifest records `eligibility_source: training_only`, `minimum_training_support: {user: 1, item: 1}`, `validation_role: tuning only` and `test_role: frozen-model evaluation only`.
- `test_future_rows_cannot_change_training_eligibility` rebuilds a synthetic dataset whose held-out users and items are replaced while timestamps and boundaries stay fixed. Boundaries, training catalog and training-row digest remain identical; only held-out digests change.
- `test_chunk_size_does_not_change_boundaries_or_outputs` compares chunk sizes 1 and 100: boundaries, splits, digests and row contents agree exactly.
- `test_unsorted_timestamp_input_partitions_by_timestamp_not_row_order` proves membership follows timestamps, not physical row order, while output order remains deterministic.
- `test_boundaries_keep_identical_timestamps_together` places five events on a boundary timestamp and proves none is split.
- `test_publication_switches_manifest_last_and_preserves_previous_generation` forces a source-hash failure after partition creation and confirms the prior manifest and published generation are untouched and no temporary files remain.
- Quality and ambiguity flags are carried for audit only. No flag, full-dataset frequency or held-out statistic is used to define eligibility.

## Runtime, memory and storage

Measurements from one validated full run:

| Measure | Value |
| --- | ---: |
| Boundary scan | 4.402 s |
| Training catalog scan | 12.096 s |
| Partition writing | 430.082 s |
| Readback and logical verification | 40.173 s |
| Input/output hashing and publication | 24.946 s |
| **Measured processing total** | **513.989 s** |
| Full-command wall clock | 554.12 s (9 min 14 s) |
| Throughput (measured / wall) | 37,259 / 34,561 rows/s |
| Peak process RSS | 2,836.6 MiB (target 4,096 MiB) |
| Input bytes | 954,311,795 |
| Three split files | 1,021,473,520 bytes (974.15 MiB) |
| Storage change | +67,161,725 bytes (+7.04%) over the identity input |

The component timings sum to 511.70 s; the remaining 2.29 s covers cross-checks and validation before publication. The split files are slightly larger than the single input because each partition carries its own Parquet footer, metadata and compression framing. No uncompressed intermediate dataset was retained.

## Validation evidence

- `python -m pytest tests/ -q` → **171 passed, 1 warning** (OpenBLAS thread guidance only). This includes 8 new Step 3.4 cases.
- `python -m ruff check .` → All checks passed.
- `python -m pip check` → No broken requirements.
- `python scripts/check_environment.py` → `OVERALL: PASS`.
- Independent verifier re-read the published files and recomputed: file sizes and SHA-256 values, footer row counts, schemas, strictly increasing source-line order, source-line coverage digest, strict chronology, training user/item sets, all four cold-start counts, candidate/unreachable counts, distinct/warm/unseen entity counts and raw/cleaned/identity fingerprints → `INDEPENDENT VERIFICATION: PASS`.
- Notebook 07 executed from a fresh WSL kernel: 12 code cells, 0 errors, 4 figures, final output `AGREEMENT: PASS`. It independently recounts cold-start categories and reproduces the coverage digest.
- Figures: `artifacts/figures/chronological_splitting/01_split_timeline.png`, `02_target_vs_achieved.png`, `03_cold_start_composition.png`, `04_catalog_coverage.png`.
- Previous dataset hashes are unchanged. The manifest records configuration SHA-256 `a5b8d1062198a70f94852fd55f20961d1194162897065815b64a935638dcd162` and implementation SHA-256 `054e6671ce8c98ef4ce5db12a603218d0be889f164e88d345165ee7010d948df`.
- `git diff --check` → clean.

## What was not done (explicit)

- No previous dataset was modified, re-written or discarded; all three raw files, the cleaned Parquet and the identity Parquet retain their approved checksums.
- No cold-start event was dropped, imputed or silently reclassified.
- No user/item index mapping, sparse matrix, popularity table, feature vocabulary or fitted model was produced.
- No metadata was collected and no quality or ambiguity flag was promoted to a predictive feature.
- No dependency was installed or version changed; no commit or push was made.
- No listener-level record or private value is reproduced in this report or the notebook.

## Limitations

- Both real boundary timestamps contained exactly one event, so the live cut did not exercise equal-timestamp grouping. Tie behavior is covered by deterministic unit tests, not by an observed tie at T80 or T90.
- A user's history can span partitions by design. Later steps must build validation/test context only from earlier allowed events; this split does not by itself construct those contexts.
- Cold-start rates are structural properties of this chronology. Test has more unseen users and items than validation, so metrics must be reported by reachability cohort rather than only as a single aggregate.
- No train-plus-validation refit is allowed for the first benchmark; validation may influence choices, but the scored model and training catalog stay frozen through final test.
- The run reflects one WSL execution. Timings and peak RSS are descriptive measurements, not guarantees.

## Next gate

Step 3.4 is completed and validated. **Step 3.5 — User–Item Mappings and Sparse Matrices — is not authorized** and will not begin until the owner approves this evidence.
