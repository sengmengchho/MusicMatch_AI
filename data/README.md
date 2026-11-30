# Data directory

This directory holds the project's datasets. Only documentation such as this
file is tracked in Git; dataset files are ignored by `.gitignore`.

## Directory purposes

| Path | Purpose |
| --- | --- |
| `data/raw/` | Immutable, untouched source files as downloaded and extracted. |
| `data/interim/` | Intermediate files produced during cleaning and validation. |
| `data/processed/` | Final Parquet events, splits, catalog tables and interaction aggregates. |
| `data/metadata/` | Cached MusicBrainz / Last.fm metadata with provenance and match status. |

## Primary source

The primary dataset is **Last.fm 1K**:

- Source: https://zenodo.org/records/6090214
- Download: `lastfm-dataset-1K.tar.gz` (the 360K artist-only archive is not the primary source)
- Local extracted folder: `data/raw/lastfm-dataset-1K/`

Expected raw files:

```text
data/raw/lastfm-dataset-1K/
├── README.txt
├── userid-profile.tsv
└── userid-timestamp-artid-artname-traid-traname.tsv
```

The event TSV has six tab-separated columns:
`user_id`, `timestamp`, `artist_mbid`, `artist_name`, `track_mbid`, `track_name`.
See `docs/dataset_inventory.md` for measured file sizes, publisher-reported
facts and pending verification items.

## Rules

1. **Keep raw data immutable.** Never edit, clean, deduplicate or re-encode files in `data/raw/`. Write derived files to `data/interim/` or `data/processed/`.
2. **Do not commit datasets.** The raw TSV is approximately 2.36 GiB; large data, private logs and restricted artifacts must stay out of GitHub.
3. **Do not re-download without approval.** The archive is already extracted locally.
4. **Record provenance.** Every derived artifact should name its source files, transformation step and configuration version.
5. **Respect licensing.** Credit Òscar Celma / Zenodo (DOI 10.5281/zenodo.6090214) and Last.fm. Review usage terms before sharing derived data or model artifacts; do not assume commercial use or redistribution rights.

## Reproduction plan

Later phases will add versioned scripts under `ml/` and configuration under
`configs/`. The intended order is:

1. Ingest and validate the raw TSV into partitioned Parquet under `data/interim/`.
2. Apply chronological train/validation/test cutoffs before fitting any filters or features.
3. Build the training-only catalog, ID mappings and sparse matrices into `data/processed/` and `artifacts/`.
4. Collect and cache permitted metadata into `data/metadata/` with match confidence and source fields.
5. Log exact counts, checksums and cutoffs in `docs/dataset_inventory.md` and the experiment manifest.

Until those scripts exist, no dataset transformation is considered reproducible.
