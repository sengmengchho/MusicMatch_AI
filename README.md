# MusicMatch AI 🎵

> Intelligent Music Recommendation System Using Hybrid Filtering

![Status](https://img.shields.io/badge/status-planning-blue)
![Python](https://img.shields.io/badge/Python-3.14.4-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-API-009688)
![React](https://img.shields.io/badge/React-Frontend-61DAFB)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Database-4169E1)
![Docker](https://img.shields.io/badge/Docker-Deployment-2496ED)

An academic Data Science project that recommends songs from historical listening behavior and music metadata. MusicMatch AI combines popularity-based recommendation, item-based collaborative filtering, Alternating Least Squares (ALS), content-based filtering, and adaptive hybrid ranking. Users can discover music without an existing listening history or mandatory account.

**Project status.** Steps 3.1–3.3 are owner-approved. [Step 3.4 chronological splitting](docs/chronological_splitting_report.md) is **completed and validated, awaiting owner approval**: all 19,150,865 identity-resolved events are partitioned into a global UTC chronology at 2008-10-16T19:54:43Z and 2009-02-02T16:02:03Z, with 80.000000% / 10.000003% / 9.999997% achieved shares and 0 events lost. Training-only eligibility defines 920 users and 1,267,416 items; cold-start cohorts are classified without dropping interactions. Step 3.5 — User–Item Mappings and Sparse Matrices — is **not authorized**.

## Table of contents

1. [Project information](#1-project-information)
2. [Requirements and scope](#2-requirements-and-scope)
3. [Dataset collection](#3-dataset-collection)
4. [End-to-end workflow](#4-end-to-end-workflow)
5. [Data preprocessing and feature engineering](#5-data-preprocessing-and-feature-engineering)
6. [Recommendation algorithms](#6-recommendation-algorithms)
7. [Model evaluation](#7-model-evaluation)
8. [System architecture](#8-system-architecture)
9. [Repository structure](#9-repository-structure)
10. [Development setup](#10-development-setup)
11. [Implementation roadmap](#11-implementation-roadmap)
12. [API contract](#12-api-contract)
13. [Database and storage](#13-database-and-storage)
14. [Testing and deployment](#14-testing-and-deployment)
15. [Team collaboration](#15-team-collaboration)
16. [Risks and success criteria](#16-risks-and-success-criteria)
17. [References and data licensing](#17-references-and-data-licensing)

---

## 1. Project information

| Field | Details |
| --- | --- |
| Institution | Institute of Technology of Cambodia (ITC) |
| Department | Applied Mathematics and Statistics (AMS) |
| Course | Advanced Programming for Data Science |
| Project | Intelligent Music Recommendation System Using Hybrid Filtering |
| Application | MusicMatch AI |
| Group | Team 5 (as stated on the proposal cover) |
| Lecturer | VANN Visal |
| Proposal submission | 26 November 2026 |
| Primary dataset | Last.fm 1K |

**Team members:** Heam Visal, Chho Sengmeng, Kong Sattha, Choub Botumraksa, Chea Sophaktra.

### 1.1 Problem statement

Music catalogs are large, and users may not know how to find songs that match their tastes. A conventional personalized recommender often needs a listening history, creating a cold-start problem for new users. MusicMatch AI should support flexible input: a favorite song, artist, genre, listening history or a combination of preferences.

### 1.2 Objectives

- Build and compare five recommendation approaches using real listening data.
- Provide relevant suggestions for both new and returning users.
- Evaluate ranking quality using Precision@K, Recall@K and NDCG@K.
- Integrate the selected models into a React / FastAPI / PostgreSQL application.
- Provide reproducible offline training and Docker Compose deployment.

## 2. Requirements and scope

### 2.1 Functional requirements

| ID | Input / function | Expected behavior |
| --- | --- | --- |
| FR-01 | No preference | Return popular songs from the available catalog. |
| FR-02 | Favorite song(s) | Return related songs; exclude supplied seeds by default. |
| FR-03 | Favorite artist(s) | Retrieve related songs from artist seeds and artist similarity. |
| FR-04 | Favorite genre(s) | Rank songs with matching metadata; report missing coverage. |
| FR-05 | Listening history | Use behavior-based recommendation, including ALS when possible. |
| FR-06 | Combined preferences | Route to the applicable models and combine rankings. |
| FR-07 | Search | Search songs and artists using canonical IDs and names. |
| FR-08 | Model comparison | Display offline evaluation results for the five models. |
| FR-09 | Feedback | Optionally record likes, dislikes and favorites with consent. |

### 2.2 Non-functional requirements

- **Reproducibility:** fixed random seeds, versioned configuration, data provenance and dependency locks.
- **Efficiency:** sparse interaction matrices, bounded candidate retrieval, cached metadata and models loaded once at API startup.
- **Reliability:** validate inputs, handle missing metadata and unknown IDs, and provide explicit fallbacks.
- **Security/privacy:** keep credentials out of Git; separate historical listener identifiers from application users; collect minimal feedback.
- **Usability:** responsive interface, clear recommendation explanations, search and empty/error/loading states.

### 2.3 Scope decisions

| In scope (MVP) | Optional / later |
| --- | --- |
| Song-level recommendations; artist-level support | User accounts and cross-device profiles |
| Five algorithms and fair offline evaluation | Online retraining and A/B tests |
| Metadata-based genre recommendations, subject to coverage | Mood/audio analysis and deep neural recommenders |
| Search, preference form, ranked results | Licensed audio previews or playback |
| React, FastAPI, PostgreSQL, Docker Compose | Cloud deployment, Redis, microservices |

No LLM, paid AI API or audio file collection is required for the MVP. The project recommends catalog items, not generates music. Do not imply access to streaming audio or recent music when the data does not support it.

## 3. Dataset collection

### 3.1 Data sources

| Source | What to collect | Used by | Priority |
| --- | --- | --- | --- |
| [Last.fm 1K (Zenodo)](https://zenodo.org/records/6090214) | Timestamped user–track listening events, artist and recording identifiers | Popularity, Item-KNN, ALS | Required |
| [MusicBrainz API](https://musicbrainz.org/doc/MusicBrainz_API) | Recording/artist metadata, genres and tags where available | Content-based, genre, hybrid | Recommended |
| [HetRec 2011 Last.fm 2K](https://grouplens.org/datasets/hetrec-2011/) | Artist tags and artist listening data | Artist-level metadata fallback | Optional |
| [Last.fm API](https://www.last.fm/api) | Track/artist tags and information, subject to API access and terms | Metadata enrichment | Optional |
| [Hugging Face Last.fm 1K](https://huggingface.co/datasets/matthewfranglen/lastfm-1k) | Prepared copy for experimentation | Alternative ingestion | Optional |
| MusicMatch AI application | User-provided preferences and feedback | Online personalization | Optional |

Use Last.fm 1K as the source of truth for historical interactions. Do not concatenate unrelated datasets as if their user IDs represented the same people. MusicBrainz IDs are useful for joining metadata, but match quality must be audited.

### 3.2 Download the primary dataset

1. Open the [original Zenodo record](https://zenodo.org/records/6090214).
2. Download `lastfm-dataset-1K.tar.gz` (not the 360K artist-only archive).
3. Record the source URL, retrieval date, archive checksum and usage terms in `docs/dataset_inventory.md`.
4. Save the archive under `data/raw/` and extract it there.
5. Keep raw files immutable; write derived data to `data/interim/` and `data/processed/`.

From the repository root (Git Bash/Linux/macOS):

```bash
mkdir -p data/raw data/interim data/processed data/metadata
# Run after downloading the archive into data/raw:
tar -xzf data/raw/lastfm-dataset-1K.tar.gz -C data/raw
find data/raw -name '*.tsv'
```

The original distribution contains approximately 19.15 million listening events from 992 users, ending in 2009. Verify actual file counts and date ranges locally. Main files:

```text
userid-timestamp-artid-artname-traid-traname.tsv
userid-profile.tsv
```

The profile file is not necessary for core recommendation. Avoid ingesting demographic fields unless a justified research question requires them.

### 3.3 Raw listening event schema

| Field | Type | Meaning |
| --- | --- | --- |
| `user_id` | string | Historical listener identifier |
| `timestamp` | datetime UTC | Time of recorded play |
| `artist_mbid` | nullable string | MusicBrainz artist ID |
| `artist_name` | string | Artist display name |
| `track_mbid` | nullable string | MusicBrainz recording ID |
| `track_name` | string | Song display name |

Each row is one observed play, not a rating. Repeated plays are signal; an unobserved play is not a dislike.

Illustrative raw events:

| user_id | timestamp (UTC) | artist_name | track_name |
| --- | --- | --- | --- |
| U01 | 2009-04-01 08:00 | Coldplay | Yellow |
| U01 | 2009-04-01 09:00 | Coldplay | Yellow |
| U01 | 2009-04-02 10:00 | Coldplay | Clocks |
| U02 | 2009-04-02 11:00 | Snow Patrol | Chasing Cars |

### 3.4 First inspection in Python

Run this in a notebook launched from the repository root, after downloading and extracting the dataset:

```python
from pathlib import Path
import pandas as pd

columns = ["user_id", "timestamp", "artist_mbid", "artist_name",
           "track_mbid", "track_name"]
path = next(Path("data/raw").rglob(
    "userid-timestamp-artid-artname-traid-traname.tsv"
))
preview = pd.read_csv(path, sep="\t", header=None,
                      names=columns, nrows=10_000, dtype="string")
print(preview.shape)
print(preview.head())
print(preview.isna().sum())
```

If using a notebook with `notebooks/` as its working directory, use `../data/raw` instead. The first rows are for schema inspection only, not a representative training set. For full ingestion, use chunked reads or a disk-backed engine, log malformed rows, and save Parquet partitions. Check disk space before extraction.

### 3.5 Metadata collection workflow

```mermaid
flowchart TD
    A[Training catalog: unique tracks and artists] --> B[Validate and deduplicate MusicBrainz IDs]
    B --> C[Recording lookup]
    C --> D{Usable track metadata?}
    D -->|Yes| E[Store track genres and tags]
    D -->|No| F[Artist metadata fallback]
    F --> G[Store provenance and match confidence]
    E --> G
    G --> H[Cache permitted metadata and audit coverage]
    H --> I[Merge with canonical track catalog]
```

Collection rules:

- Start with 100–500 unique training tracks to audit ID resolution and genre availability; expand only after this audit.
- Use a meaningful User-Agent with project name/version and a real contact address. Respect the public MusicBrainz rate limit (no more than one request per second), retry with backoff, and cache permitted responses.
- Fetch by recording MBID first; only use artist/title search when a recording ID is missing or invalid. Reject ambiguous matches. Never fabricate missing genres.
- Record whether each feature is recording-level, artist-level or absent. Artist genre is a proxy, not necessarily a song's exact genre.
- Keep metadata collection offline, outside the live recommendation API. If the dataset grows, evaluate permitted bulk downloads instead of mass API requests.
- Current metadata may be newer than the historical test period. Disclose this limitation; a strict historical evaluation requires metadata available at the cutoff.

Example lookup (replace the MBID and contact with real values):

```python
import requests

mbid = "REPLACE_WITH_VALID_RECORDING_MBID"
response = requests.get(
    f"https://musicbrainz.org/ws/2/recording/{mbid}",
    params={"inc": "genres+tags", "fmt": "json"},
    headers={"User-Agent": "MusicMatchAI/0.1 (REAL_TEAM_CONTACT)"},
    timeout=30,
)
response.raise_for_status()
metadata = response.json()
```

This is a single lookup template, not the batch collector. Implement global throttling, retry handling and caching before repeating it.

### 3.6 Expected data artifacts

| File under `data/processed/` unless noted | Contents |
| --- | --- |
| `events/` | Valid cleaned listening events, partitioned Parquet |
| `splits/` | Chronological train/validation/test Parquet generations; resolve current files via the splitting manifest |
| `tracks.parquet` | Canonical track ID, display name, artist and MBID |
| `artists.parquet` | Canonical artist IDs and names |
| `train_interactions.parquet` | User ID, track ID, play count from training only |
| `train_artist_interactions.parquet` | User ID, artist ID, training play count |
| `data/metadata/tracks_metadata.parquet` | Genres, tags, source, match status |
| `artifacts/mappings/` | Stable user/item ID-to-index mappings |
| `artifacts/matrices/user_item.npz` | SciPy sparse training interaction matrix |
| `artifacts/matrices/item_features.npz` | Sparse content features aligned to the catalog |

Measure counts, invalid IDs, duplicates, metadata coverage and train/test overlap; do not report unmeasured values.

## 4. End-to-end workflow

### 4.1 Offline data science workflow

```mermaid
flowchart TD
    A[Last.fm 1K raw events] --> B[Ingest, validate, clean]
    B --> C[Chronological train / validation / test split]
    C --> D[Training-only EDA, filtering and catalog]
    D --> E[Aggregate user-item and user-artist counts]
    D --> M[MusicBrainz metadata enrichment]
    E --> F[Sparse interaction matrix]
    M --> G[TF-IDF metadata vectors]
    F --> P[Popularity]
    F --> K[Item-KNN]
    F --> L[Implicit ALS]
    G --> Q[Content-based]
    P --> H[Adaptive hybrid]
    K --> H
    L --> H
    Q --> H
    H --> V[Validation: tune models and weights]
    C --> V
    V --> T[Freeze protocol and evaluate held-out test]
    C --> T
    T --> S[Export model artifacts, catalog and metrics]
```

The validation and test partitions must never be used to compute training play counts, filtering thresholds or fitted model features. The arrows from the split to evaluation indicate held-out inputs only.

### 4.2 Online recommendation workflow

```mermaid
flowchart TD
    A[User selects song, artist, genre or history] --> B[React preference form]
    B --> C[FastAPI validates IDs and top_k]
    C --> D[Resolve catalog seeds and choose eligible models]
    D --> E[Generate model candidates]
    E --> F[Normalize scores and apply adaptive weights]
    F --> G[Exclude seeds / seen items, deduplicate, rank]
    G --> H{Enough eligible results?}
    H -->|No| I[Fill from compatible popularity fallback]
    H -->|Yes| J[Fetch song metadata from PostgreSQL]
    I --> J
    J --> K[Return ranked JSON with reasons]
    K --> L[React displays recommendations]
    L -. Optional consented feedback .-> M[PostgreSQL]
```

The online service loads exported artifacts. It does not retrain ALS or call metadata APIs per request.

## 5. Data preprocessing and feature engineering

### 5.1 Cleaning and EDA

1. Assign the six raw columns; parse timestamps as UTC and audit malformed rows.
2. Remove confirmed duplicate event records, not all repeated user–song interactions.
3. Normalize text for matching (Unicode, case, whitespace); retain original display names.
4. Resolve MBIDs where possible; use conservative artist/title fallback IDs with provenance. Avoid merging different recordings solely because titles match.
5. Split by global time cutoffs before fitting filters or features; derive training catalog and minimum support from training only.
6. Inspect training user activity, popularity, long-tail distribution, matrix sparsity, timestamps and missing metadata.
7. Aggregate play counts and build deterministic index mappings.
8. Export sparse matrices; avoid dense full item-by-item similarity matrices.

Suggested first filtering experiment: retain training tracks listened to by at least 5 distinct training users, then adjust using validation. Record how many events/tracks/users were removed and how many held-out relevant items become unreachable.

### 5.2 Interaction matrix

Let `R[u, i]` be the training play count for user `u` and track `i`.

| User | Yellow | Clocks | Chasing Cars |
| --- | ---: | ---: | ---: |
| U01 | 2 | 1 | 0 |
| U02 | 4 | 0 | 3 |
| U03 | 0 | 2 | 4 |

Zero means no observed interaction. Use `scipy.sparse.csr_matrix`, with stable user and track index mappings. Test binary counts, raw counts and `log1p(play_count)` weighting on validation.

### 5.3 Content features

Construct a document per track from available normalized genre and tag features. Optionally add a separately weighted artist feature. Fit TF-IDF on the training catalog and transform other eligible catalog items without refitting on held-out behavior. Preserve multi-word genres, for example `alternative_rock`. Empty metadata requires a documented fallback; do not rank all-zero vectors as useful similarities.

## 6. Recommendation algorithms

| Model | Input | Output | Main purpose |
| --- | --- | --- | --- |
| Popularity | Training interaction counts | Global ranked songs | Cold-start baseline |
| Item-KNN | Item × user sparse matrix | Similar songs | Song-seed recommendations |
| Implicit ALS | User × item sparse matrix | Latent preference scores | Personalization |
| Content-based | Track metadata vectors | Content similarity | Genre and song similarity |
| Adaptive hybrid | Eligible model rankings/scores | Combined Top-K | Flexible input |

### 6.1 Popularity baseline

Rank by the number of distinct training listeners (primary baseline); compare total plays as a variant. Return the most popular eligible songs and exclude previously seen items where appropriate.

```python
popular = (train_interactions.groupby("track_id")["user_id"]
           .nunique().sort_values(ascending=False))
```

### 6.2 Item-based collaborative filtering (KNN)

Songs are similar when their listener vectors are similar. Use cosine similarity:

`similarity(a, b) = (a · b) / (||a|| × ||b||)`

Train on the transposed CSR interaction matrix (items × users). For one seed, retrieve its nearest neighbors; for multiple seeds, combine neighbor scores and remove the seeds. Use artist seeds drawn from representative training tracks for favorite-artist input. Limit neighbor retrieval rather than allocating an entire item-by-item matrix.

```python
from sklearn.neighbors import NearestNeighbors
knn = NearestNeighbors(metric="cosine", algorithm="brute")
knn.fit(user_item_matrix.T.tocsr())
```

### 6.3 Alternating Least Squares (ALS)

Implicit ALS learns user and item factor vectors. Observed positive interactions imply preference with higher confidence; unobserved interactions have lower confidence. A common conceptual model uses `p_ui = 1[r_ui > 0]`, `c_ui = 1 + alpha * r_ui`, and optimizes weighted prediction error plus L2 regularization. Scores are dot products of the learned factors, not probabilities.

```python
from implicit.als import AlternatingLeastSquares
als = AlternatingLeastSquares(
    factors=64, regularization=0.01, iterations=20,
    alpha=10, random_state=42, use_gpu=False,
)
als.fit(user_item_matrix)
```

These are starting hyperparameters, not measured optimal settings. Use the pinned `implicit` library's confidence-weight conventions consistently; avoid multiplying confidence by alpha twice.

For existing training users, rank using their learned factors. For a new app user with valid seed tracks, optionally infer a fresh user factor from fixed item factors using the library's recalculation API. If unavailable, use Item-KNN and content-based recommendations rather than pretending the new user has a training ID.

### 6.4 Content-based filtering

Use TF-IDF on track/artist tags and genres, then cosine nearest neighbors. Build a user profile by averaging feature vectors of available seed songs or encoding selected genre terms with the same fitted vectorizer. Artist-only seeds can be represented by their available track metadata.

```python
from sklearn.feature_extraction.text import TfidfVectorizer
vectorizer = TfidfVectorizer()
item_features = vectorizer.fit_transform(tracks["content_features"])
```

No audio features or mood labels are assumed. A valid genre filter must be respected by all candidate sources when the user selects it as a strict filter.

### 6.5 Adaptive hybrid ranking

Retrieve a bounded candidate list from each eligible model, union the lists, then normalize scores consistently. For example, use a per-query rank-based score `s = 1 / rank` for retrieved items, with zero for missing candidates. Combine normalized scores:

`hybrid_score(i) = Σ w_m × score_m(i)`

Renormalize the weights of eligible models to sum to 1. Use stable tie-breaking. Tune weights on validation, never test. Rank-based fusion is an initial recommendation; calibrated score fusion is an alternative experiment.

| Input case | Popularity | Item-KNN | ALS | Content |
| --- | ---: | ---: | ---: | ---: |
| No preference | 1.00 | 0 | 0 | 0 |
| Song seed(s) | 0.10 | 0.50 | 0 | 0.40 |
| Artist seed(s) | 0.15 | 0.40 | 0 | 0.45 |
| Genre only | 0.30 | 0 | 0 | 0.70 |
| Known user/history | 0.10 | 0.25 | 0.45 | 0.20 |

Illustrative starting weights only. If a source has no usable candidates (e.g., missing tags), exclude that source and renormalize. If strict filters leave too few results, return fewer results with an explanation rather than silently violating preferences.

### 6.6 Shared model interface

Implement a consistent interface for offline evaluation and FastAPI integration:

```python
# Conceptual contract; implement in packages/recommender/.
# fit(training_data, config) -> model
# recommend(context, top_k) -> list of (track_id, score, evidence)
# save(artifact_dir) / load(artifact_dir)
```

Keep common candidate eligibility, seen-item filtering and tie-breaking centralized so model comparisons are fair.

## 7. Model evaluation

### 7.1 Protocol

- Use the approved global UTC cutoffs (80% training, 10% validation, 10% test), keeping equal timestamps together. Step 3.4 records the exact boundaries and achieved shares in `artifacts/metrics/chronological_splitting.json`.
- Define song discovery as predicting **new-to-user tracks** in held-out periods. Exclude prior known tracks from candidates and relevance sets consistently.
- Main warm-start comparison: common training catalog and eligible users. Report catalog reachability, excluded users and out-of-catalog test items separately.
- For validation, derive user context only from training events. For final testing, freeze the training model and scoring context. Update seen-item exclusions through the validation period and use the Step 2.7 evaluation policy.
- Evaluate new-user simulations by withholding users from model training, revealing one or several seed songs, and testing on later unseen songs. Keep completely empty-input popularity evaluation separate.
- Evaluate genre-only inputs separately if metadata supports a defensible test scenario.
- Use full eligible-catalog ranking where feasible; otherwise document fixed, reproducible candidate sampling. Do not compare models with different candidate sets.

### 7.2 Metrics

| Metric | Meaning |
| --- | --- |
| Precision@K | Relevant recommendations divided by K |
| Recall@K | Relevant recommendations divided by all eligible held-out relevant songs |
| NDCG@K | Discounted ranking quality relative to ideal ranking |
| Catalog coverage | Fraction of eligible songs recommended across users |
| Metadata coverage | Fraction of catalog with usable metadata |
| Inference latency | Measured API/model response time (e.g., median and p95) |

Use binary relevance (a held-out distinct song is relevant) for the initial experiments. Compute user-level metrics, then macro-average across eligible users. Define handling of empty relevance sets before evaluation; record excluded counts. Evaluate K = 5, 10 and 20 where the catalog permits.

### 7.3 Results template

| Model | Precision@10 | Recall@10 | NDCG@10 | Coverage |
| --- | ---: | ---: | ---: | ---: |
| Popularity | TBD | TBD | TBD | TBD |
| Item-KNN | TBD | TBD | TBD | TBD |
| ALS | TBD | TBD | TBD | TBD |
| Content-based | TBD | TBD | TBD | TBD |
| Hybrid | TBD | TBD | TBD | TBD |

Do not invent metrics or promise that hybrid always wins. Save results as JSON/CSV, compare baselines, run an ablation study (hybrid without each component), and document where the model fails. A strong grade comes from rigorous methodology and reproducibility, not an unsupported 90% accuracy claim.

## 8. System architecture

```mermaid
flowchart LR
    U[User browser] --> FE[React + TypeScript]
    FE -->|REST JSON| API[FastAPI]
    API --> DB[(PostgreSQL catalog and feedback)]
    API --> ML[Shared recommendation package]
    ML --> AR[(Versioned model artifacts)]
    subgraph OFF[Offline training]
        RAW[Last.fm + metadata] --> PIPE[Preprocessing and experiments]
        PIPE --> TRAIN[Training and evaluation]
    end
    TRAIN -->|Export models, mappings, metrics| AR
    TRAIN -->|Import catalog| DB
```

Use a modular monolith: one FastAPI application with a reusable Python recommendation package. Keep the training scripts separate from the runtime service. The Docker Compose runtime comprises frontend, backend and PostgreSQL; a training job may run locally or as a separate Compose profile.

| Layer | Technologies |
| --- | --- |
| Data | Python, Pandas, PyArrow/Parquet, NumPy, SciPy |
| Experiments | JupyterLab, Matplotlib, Seaborn |
| ML | Scikit-learn, Implicit |
| Backend | FastAPI, Pydantic, SQLAlchemy, Alembic |
| Frontend | React, TypeScript, Vite, optional Tailwind CSS |
| Database | PostgreSQL |
| Testing | pytest, FastAPI TestClient, frontend tests |
| Deployment | Docker, Docker Compose |
| Collaboration | Git, GitHub |

## 9. Repository structure

Proposed monorepo. The shared recommender package prevents duplicate model implementations between notebooks, training scripts and the API.

```text
musicmatch-ai/
├── README.md
├── .gitignore
├── .env.example
├── pyproject.toml                 # Shared Python package configuration
├── requirements-dev.txt           # Windows lock preserved for traceability
├── requirements-linux.txt         # Validated WSL/Linux lock file
├── compose.yaml                   # Frontend, API, PostgreSQL
├── configs/
│   └── training.yaml              # Seeds, cutoffs, thresholds, hyperparameters
├── docs/
│   ├── proposal.pdf
│   ├── requirements.md
│   ├── dataset_inventory.md
│   ├── architecture.md
│   ├── evaluation_protocol.md
│   └── api_contract.md
├── data/                          # Large/private files ignored by Git
│   ├── README.md
│   ├── raw/
│   ├── interim/
│   ├── metadata/
│   └── processed/
├── notebooks/
│   ├── 01_dataset_audit.ipynb
│   ├── 02_preprocessing.ipynb
│   ├── 03_eda.ipynb
│   ├── 04_popularity.ipynb
│   ├── 05_item_knn.ipynb
│   ├── 06_als.ipynb
│   ├── 07_content_based.ipynb
│   ├── 08_hybrid.ipynb
│   └── 09_evaluation.ipynb
├── ml/                            # Offline pipeline and CLI scripts
│   ├── __init__.py
│   ├── data_collection/
│   │   ├── __init__.py
│   │   ├── ingest.py
│   │   └── collect_metadata.py
│   ├── preprocessing/
│   │   ├── __init__.py
│   │   ├── clean.py
│   │   ├── split.py
│   │   └── build_matrix.py
│   ├── evaluation/
│   │   ├── __init__.py
│   │   ├── metrics.py
│   │   └── evaluate.py
│   └── train.py
├── packages/
│   └── recommender/               # Importable shared Python inference code
│       ├── __init__.py
│       ├── contracts.py
│       ├── popularity.py
│       ├── item_knn.py
│       ├── als.py
│       ├── content_based.py
│       ├── hybrid.py
│       ├── candidates.py
│       └── artifacts.py
├── artifacts/                     # Generated, versioned outside Git as needed
│   ├── models/
│   ├── matrices/
│   ├── mappings/
│   ├── metrics/
│   └── manifest.json
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── migrations/
│   └── app/
│       ├── __init__.py
│       ├── main.py
│       ├── api/
│       ├── core/
│       ├── db/
│       ├── models/
│       ├── schemas/
│       ├── repositories/
│       └── services/
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── public/
│   └── src/
│       ├── components/
│       ├── pages/
│       ├── services/
│       ├── hooks/
│       ├── types/
│       └── App.tsx
└── tests/
    ├── fixtures/                  # Synthetic, small reproducible data
    ├── unit/
    └── integration/
```

`pyproject.toml` should configure package discovery so `recommender` resolves from `packages/`. Install the shared package in training and backend environments. Docker backend builds should use the repository root as build context so they can include the shared package. Keep model code in the package and notebooks focused on exploration and results.

## 10. Development setup

### 10.1 Prerequisites

- Git and GitHub account
- Python 3.14.4 in WSL Ubuntu 26.04 LTS (validated; `pyproject.toml` requires `>=3.14,<3.15`)
- Node.js supported by the selected Vite release
- PostgreSQL locally or through Docker
- Docker Engine/Desktop and Docker Compose
- 16 GB RAM recommended; start with at least 10–20 GB free storage and adjust after measuring data size

CPU is sufficient for the initial models. Use a smaller representative user sample first if resources are limited. The commands below use Git Bash, Linux or macOS unless otherwise noted.

### 10.2 Initialize the repository (new project)

```bash
mkdir musicmatch-ai
cd musicmatch-ai
git init
mkdir -p docs configs notebooks data/{raw,interim,metadata,processed}
mkdir -p artifacts/{models,matrices,mappings,metrics}
mkdir -p ml/{data_collection,preprocessing,evaluation} packages/recommender
mkdir -p backend/app tests/{fixtures,unit,integration}
```

Place this README at the repository root. Create the shared package configuration and module files during implementation. Do not re-run `git init` or recreate the frontend if cloning an existing repository.

### 10.3 Approved Python environment (Step 2.2)

The recommended and fully validated interpreter is `/usr/bin/python3` (Python
3.14.4) in WSL 2 Ubuntu 26.04 LTS with the dedicated environment
`/home/meng/.venvs/musicmatch-ai-linux`. Direct dependency versions are defined
in `pyproject.toml`; the validated platform-specific lock file is
`requirements-linux.txt`. From the WSL repository path, verify with:

```bash
cd /mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai
source /home/meng/.venvs/musicmatch-ai-linux/bin/activate
python -m pip check
python scripts/check_environment.py
python -m pytest tests/unit/test_environment.py -v
python -m ruff check scripts tests/unit/test_environment.py
python -m jupyter kernelspec list
```

Recreate the same dependency set in a new Linux environment with:

```bash
python -m pip install --only-binary=:all: -r requirements-linux.txt
```

The older Windows `.venv/` is preserved but is not usable because Application
Control blocks required native extensions. Do not install
`requirements-dev.txt` on Linux; it contains Windows-only transitive entries.
Do not use the blocked Windows environment for development; see
`docs/environment_setup.md` for full setup evidence and troubleshooting.

### 10.3.2 Verify the original dataset (Step 2.3)

The original Last.fm 1K files are verified with a streaming, read-only verifier:

```bash
cd /mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai
source /home/meng/.venvs/musicmatch-ai-linux/bin/activate
python -m ml.data_collection.verify_dataset \
  --data-dir data/raw/lastfm-dataset-1K \
  --output artifacts/metrics/dataset_verification.json
```

The generated report records file sizes, local MD5/SHA-256 fingerprints,
publisher MD5 comparisons, the independent event count, structural counts and
bounded sample findings. Detailed measured evidence is in
`docs/dataset_inventory.md`. The report is ignored by Git. Raw files were not
modified, cleaned, split or converted. Do not mark the dataset ready for model
training; Step 2.5 audited quality but did not clean or prepare the data.

### 10.3.3 Explore the dataset (Step 2.4)

The exploration notebook reads a reproducible 100,000-event random sample in one
streaming pass and produces the exploratory report and figures:

```bash
cd /mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai
source /home/meng/.venvs/musicmatch-ai-linux/bin/activate
python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.kernel_name=musicmatch-ai-linux \
  --ExecutePreprocessor.timeout=900 \
  notebooks/01_dataset_exploration.ipynb
```

The notebook has 18 sections covering provenance, sampling, schema, implicit
feedback, descriptive statistics, user/artist/item popularity, long-tail
behaviour, temporal patterns, missing values, the user–item matrix, density and
sparsity, algorithm connections, leakage awareness and findings. It uses the
`musicmatch-ai-linux` kernel and writes `artifacts/metrics/dataset_exploration.json`
plus figures under `artifacts/figures/exploration/`; both locations are ignored by
Git. Sample-level results are summarized in `docs/dataset_exploration_summary.md`.

A standalone sampler is also available for reproducibility checks:

```bash
python -m ml.data_collection.explore_dataset \
  --output artifacts/metrics/dataset_exploration_reproducibility.json
```

The sample is never persisted as a dataset. No cleaning, deduplication, encoding
repair, imputation, permanent ID resolution, filtering, split, Parquet export,
metadata collection or model training is performed in Step 2.4.

### 10.3.4 Audit the full dataset (Step 2.5)

Step 2.5 audits **all 19,150,868 events** in one memory-bounded streaming pass.
Run the CLI to regenerate the machine-readable report:

```bash
cd /mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai
source /home/meng/.venvs/musicmatch-ai-linux/bin/activate
python -m ml.data_collection.audit_dataset \
  --output artifacts/metrics/dataset_quality_audit.json
```

Then execute the presentation notebook from a fresh kernel:

```bash
python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.kernel_name=musicmatch-ai-linux \
  --ExecutePreprocessor.timeout=900 \
  notebooks/02_dataset_quality_audit.ipynb
```

The CLI audits record accounting, missing values (empty/whitespace/invalid),
MBID format, timestamp validity and distribution, encoding anomalies, exact versus
hash-based count classification, byte-confirmed duplicate candidates, identity
consistency, catalog cardinality and matrix density/sparsity. It writes `artifacts/metrics/dataset_quality_audit.json`; the
notebook writes 12 figures to `artifacts/figures/quality_audit/`. Both locations
are Git-ignored. The notebook recomputes derived quantities from the JSON and
asserts agreement. The helper accepts `--project-root`, `--data-dir`,
`--expected-total-records` and `--no-total-check`. Unit tests are synthetic only
(`python -m pytest tests/unit/test_dataset_audit.py -q`) and never open the real
dataset.

Full measured findings and limitations are documented in
`docs/dataset_quality_report.md`. The audit is read-only: it does **not** clean,
dedupe, repair, impute, filter, split or re-export the raw data, and it does not
train a model.

Step 2.6 used a separate read-only collector. With a real local
`MUSICBRAINZ_USER_AGENT`, reproduce the report and notebook with:

```bash
source /home/meng/.venvs/musicmatch-ai-linux/bin/activate
python -m ml.data_collection.metadata_pilot \
  --project-root /mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai \
  --output artifacts/metrics/metadata_pilot.json
python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.kernel_name=musicmatch-ai-linux \
  --ExecutePreprocessor.timeout=900 \
  notebooks/03_musicbrainz_metadata_pilot.ipynb
```

The first run makes throttled network requests; later runs reuse the ignored
cache. Final verification (2 December 2026) regenerated the report from cached
metadata with no pilot expansion: it passed 16/16 checks, reused 329 cached
responses and made one network request for the intentionally uncached 404 case.
Coverage is reported per popularity stratum with design-based population
weighting (lookup success 99.91%, genres 46.12% and tags 49.09% of the MBID pool).
Blank-MBID matches are described as **high-confidence candidates**, not verified
identities, and every `assigned_track_mbid` remains null. The legacy live run
recorded 426 attempts and at least 467 wire requests; the corrected client now
throttles every actual HTTP request, including each redirect hop. Full evidence is
in `docs/musicbrainz_metadata_report.md`.

### 10.4 Initialize the frontend (when starting web development)

```bash
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install
npm run dev
```

For reproducible team work, commit `package-lock.json` and use `npm ci` for subsequent clones. Set `VITE_API_BASE_URL=http://localhost:8000/api/v1` in `frontend/.env.local` for local development.

### 10.5 Configuration and secrets

Create `.env.example` containing placeholders:

```dotenv
POSTGRES_DB=musicmatch
POSTGRES_USER=musicmatch
POSTGRES_PASSWORD=CHANGE_ME_LOCALLY
DATABASE_URL=postgresql+psycopg://musicmatch:CHANGE_ME_LOCALLY@localhost:5432/musicmatch
ARTIFACT_DIR=artifacts
CORS_ORIGINS=http://localhost:5173
MUSICBRAINZ_USER_AGENT=MusicMatchAI/0.1 (REPLACE_WITH_CONTACT)
```

Copy it to `.env` locally and replace the values. For Docker, configure `DATABASE_URL` to use the `db` service hostname rather than `localhost`, and set `ARTIFACT_DIR` to the mounted container path. Keep `.env` out of Git. Do not put API secrets in `VITE_*` variables because those are public browser configuration.

Suggested `.gitignore`:

```gitignore
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
.ipynb_checkpoints/
.env
.env.*
!.env.example
node_modules/
dist/
data/raw/
data/interim/
data/metadata/
data/processed/
artifacts/
```

Commit documentation, synthetic test fixtures, scripts, configurations and lockfiles — not large or restricted datasets, private logs or unreviewed model artifacts.

### 10.6 Run commands after implementation

The following commands define the planned CLI contract. They will work only after the corresponding modules, argument parsing, migrations and Compose services have been implemented. Run from the repository root:

```bash
python -m ml.data_collection.ingest --config configs/training.yaml
python -m ml.preprocessing.clean --config configs/training.yaml
python -m ml.preprocessing.split --config configs/training.yaml
python -m ml.data_collection.collect_metadata --config configs/training.yaml
python -m ml.preprocessing.build_matrix --config configs/training.yaml
python -m ml.train --config configs/training.yaml
python -m ml.evaluation.evaluate --config configs/training.yaml
python -m pytest tests -q
```

For local API (after database setup, migrations and model export):

```bash
python -m uvicorn backend.app.main:app --reload --port 8000
```

For migrations (after configuring Alembic paths and database environment):

```bash
python -m alembic -c backend/alembic.ini upgrade head
```

For frontend, in a separate terminal:

```bash
cd frontend
npm ci
npm run dev
```

Local addresses: frontend `http://localhost:5173`, API docs `http://localhost:8000/docs`, API health `http://localhost:8000/api/v1/health` (planned).

## 11. Implementation roadmap

Seven-week schedule proposed for planning; confirm the actual deadline with the lecturer. Do not begin with the UI or tune hybrid weights before the data and evaluation protocol are stable.

```mermaid
gantt
    title MusicMatch AI - relative seven-week plan
    dateFormat YYYY-MM-DD
    axisFormat %d %b
    section Data
    Requirements and setup       :a1, 2026-12-01, 7d
    Dataset collection and EDA   :a2, 2026-12-01, 14d
    section Machine learning
    Popularity and Item-KNN      :b1, 2026-12-08, 14d
    ALS and content-based        :b2, 2026-12-15, 14d
    Hybrid and validation        :b3, 2026-12-22, 14d
    Final evaluation             :b4, 2027-01-05, 7d
    section Application
    Backend and frontend         :c1, 2026-12-15, 28d
    Integration and Docker       :c2, 2027-01-05, 7d
    section Delivery
    Report, demo and final tests :d1, 2027-01-12, 7d
```

Dates above are illustrative, not an official academic schedule. The phase gates below determine readiness.

| Phase | Implementation tasks | Required output / acceptance gate |
| --- | --- | --- |
| 1. Requirements | Agree on scope, data sources, algorithms, protocol, team roles | Reviewed README, requirements, architecture and dataset inventory template |
| 2. Dataset collection | Download archive; audit schema, rows, timestamp range, identifiers and terms; sample metadata | Raw data verified; audit notebook; documented metadata match/coverage rates |
| 3. Preprocessing and EDA | Clean, split chronologically, filter using train, aggregate, map IDs and create sparse matrices | Reproducible preprocessing; split tests; processed Parquet and EDA charts |
| 4. Popularity | Rank by training-only listeners; test cold-start and exclusions | First working notebook and baseline metrics |
| 5. Collaborative filtering | Build item-KNN and multi-seed aggregation | Song-to-song recommendations; saved model and metrics |
| 6. ALS | Train, tune on validation, verify mappings and optional new-user fold-in | ALS model artifacts; benchmark and inference tests |
| 7. Content-based | Merge metadata, fit TF-IDF, implement genre inputs | Measured feature coverage; content results and missing-metadata fallback |
| 8. Hybrid | Implement routing, normalization, candidate fusion, validation-based weights | Hybrid model and ablation plan; deterministic ranked results |
| 9. Evaluation | Freeze configuration; compare models and cohorts; measure latency/coverage | Test metrics, comparison plots, error analysis and manifest |
| 10. Application | Implement DB migrations, FastAPI routes and React UI; integrate shared models | Functional search, recommendation, model comparison and optional feedback |
| 11. Deployment | Docker Compose, health checks, artifact mounting, tests, report and demo | Reproducible startup; end-to-end smoke test; final deliverables |

### 11.1 Phase 1 checklist — blueprint drafted

The blueprint in this README is complete; team sign-off on the items below is still pending.

- [ ] Confirm group number and submission requirements with the lecturer.
- [ ] Agree on song-level primary recommendation with artist support.
- [ ] Confirm Last.fm 1K and MusicBrainz enrichment as the initial data plan.
- [ ] Review dataset/API usage terms and attribution obligations.
- [ ] Agree on discovery evaluation, time cutoffs, candidate policy and model list.
- [ ] Confirm repository structure, configuration conventions and team assignments.
- [ ] Create the shared GitHub repository and review this README.

### 11.2 Phase 2 checklist — approved

Steps 2.1–2.6 are complete and the owner approved the corrected metadata pilot. Step 2.7 documents the [preprocessing and evaluation policy](docs/preprocessing_policy.md) and [metadata strategy](docs/metadata_strategy.md).

- [x] Create Python environment and record installed versions.
- [x] Download and extract the original Last.fm 1K archive.
- [x] Verify checksums where provided; inventory original files.
- [x] Read a bounded sample; confirm the six-column format.
- [x] Run a reproducible bounded exploration notebook and record sample-level findings.
- [x] Audit missing IDs, malformed lines, duplicate event candidates and timestamp range.
- [x] Measure full data volume and resource usage; choose chunk sizes.
- [x] Run a limited MusicBrainz metadata collection experiment with a real local User-Agent contact.
- [x] Record successful matches, ambiguous matches and genre/tag coverage.
- [x] Document baseline name features, provisional song keys and selective cached enrichment under the approved Phase 2 policies.

### 11.3 Phase 3–11 checkpoints

- [ ] Validate train/validation/test chronology and leakage prevention.
- [ ] Export deterministic sparse matrices and catalog ID mappings.
- [ ] Train and save each individual recommendation model.
- [ ] Validate hybrid ranking and perform ablation experiments.
- [ ] Report held-out model results without fabricating performance.
- [ ] Connect model artifacts to FastAPI and verify results against offline inference.
- [ ] Implement React forms, search, result cards and errors/empty states.
- [ ] Create migrations, catalog import and Docker runtime services.
- [ ] Run unit, integration and end-to-end smoke tests.
- [ ] Complete final report, slides and live demonstration.

## 12. API contract

Planned prefix: `/api/v1`. Keep response schemas typed with Pydantic and mirror them in frontend TypeScript types.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Service, DB and artifact readiness |
| GET | `/tracks/search?q=...` | Find canonical tracks (paginated) |
| GET | `/artists/search?q=...` | Find artists (paginated) |
| GET | `/genres` | List supported genres |
| GET | `/tracks/{track_id}` | Track details |
| GET | `/recommendations/popular` | Cold-start popularity |
| POST | `/recommendations` | Generate ranked recommendations |
| POST | `/feedback` | Optional consented user feedback |
| GET | `/models` | Models and availability |
| GET | `/models/metrics` | Published offline experiment metrics |

Example request (illustrative IDs):

```json
{
  "favorite_track_ids": ["S001"],
  "favorite_artist_ids": [],
  "genres": ["alternative rock"],
  "history_track_ids": [],
  "genre_mode": "preference",
  "model": "hybrid",
  "top_k": 10
}
```

Example response (simulated, not measured):

```json
{
  "requested_model": "hybrid",
  "models_used": ["popularity", "item_knn", "content_based"],
  "artifact_version": "example-v1",
  "recommendations": [
    {
      "track_id": "S003",
      "track_name": "Chasing Cars",
      "artist_name": "Snow Patrol",
      "score": 0.74,
      "reason": "Similar listening patterns and available music tags"
    }
  ],
  "warnings": []
}
```

Implementation rules: validate `top_k` (initial range 1–50), input sizes and model names; distinguish invalid IDs from empty preferences; return a documented fallback or meaningful error if a chosen model is unavailable. Never present a hybrid ranking score as a probability of liking a song. Explanations must reflect actual evidence used by the model.

## 13. Database and storage

### 13.1 Conceptual ERD

```mermaid
erDiagram
    ARTISTS ||--o{ TRACKS : has
    TRACKS ||--o{ TRACK_GENRES : classified_as
    GENRES ||--o{ TRACK_GENRES : labels
    USERS ||--o{ USER_INTERACTIONS : performs
    TRACKS ||--o{ USER_INTERACTIONS : receives
    ARTISTS {
        string artist_id PK
        string name
        string musicbrainz_id
    }
    TRACKS {
        string track_id PK
        string artist_id FK
        string title
        string musicbrainz_id
    }
    GENRES {
        int genre_id PK
        string name
    }
    TRACK_GENRES {
        string track_id PK, FK
        int genre_id PK, FK
        string source
    }
    USERS {
        uuid user_id PK
        datetime created_at
    }
    USER_INTERACTIONS {
        uuid interaction_id PK
        uuid user_id FK
        string track_id FK
        string event_type
        datetime created_at
    }
```

Initial schema uses one primary artist per track, consistent with the primary source. Multi-artist credits can be normalized into a junction table later. Application users and historical listening data use separate identifiers.

### 13.2 Storage responsibilities

| Storage | Responsibility |
| --- | --- |
| Raw TSV | Original immutable source data |
| Parquet | Clean historical events, splits and aggregated interactions |
| SciPy NPZ | Sparse matrices and aligned features |
| Model artifacts | ALS factors, fitted vectorizer, mappings, optional neighbor index |
| PostgreSQL | Searchable catalog, genres, application users and optional feedback |
| JSON/CSV | Configuration manifest and evaluation metrics |

Do not import every historical play into PostgreSQL for the initial runtime. Import only the catalog needed for serving. Use primary/foreign keys, unique constraints on canonical identifiers as appropriate, and indexes for searches and foreign keys. Use an idempotent import operation and transaction boundaries.

### 13.3 Artifact contract

Every export should have a manifest containing model/config version, code commit, library versions, source checksums, split cutoffs, catalog/mapping checksums, model availability and metrics file paths. Check these when starting the API. Save/load only trusted artifacts; serialized Python objects can execute code when loaded.

## 14. Testing and deployment

### 14.1 Test plan

| Test area | Required checks |
| --- | --- |
| Data ingestion | Schema, malformed lines, UTC parsing, preserved repeated plays |
| Splitting | No training event after train cutoff; validation/test isolated |
| Feature engineering | Matrix dimensions, ID mapping consistency, no NaN/invalid scores |
| Popularity | Expected ranking from synthetic counts; no leakage |
| Item-KNN | Known nearest items, no self-recommendations |
| ALS | Fit/load/recommend smoke test; unknown-user fallback |
| Content | Expected similarity, genre filter, zero-vector fallback |
| Hybrid | Weight normalization, model availability, deduplication, deterministic ties |
| Metrics | Hand-computed Precision, Recall, NDCG test cases; empty relevance policy |
| API | Valid/invalid IDs, empty input, bounds, missing artifact readiness |
| Integration | Offline vs API results for same context and artifact version |
| Frontend | Search, selection, loading/error/empty states and displayed results |
| Deployment | Startup, migrations, catalog import, readiness and end-to-end request |

Use synthetic fixtures, not the full source dataset, for fast tests and continuous integration.

### 14.2 Docker deployment design

Compose service names: `db`, `backend`, `frontend`. Use a persistent PostgreSQL volume and read-only model artifact mount. Keep training optional and separate from runtime. Add database health checks and an explicit migration/catalog import step. Use development-only credentials locally, not in a public deployment. Do not expose the database externally unless necessary.

After implementing `compose.yaml`, Dockerfiles, migrations and catalog import, and after exporting compatible model artifacts:

```bash
docker compose config
docker compose build
docker compose up -d db
# Once db is healthy, run the migration and catalog import commands.
# These assume the backend service and Alembic config are implemented:
docker compose run --rm backend python -m alembic -c backend/alembic.ini upgrade head
# Run your implemented, idempotent catalog import command here.
docker compose up -d
docker compose ps
docker compose logs --tail=100 backend
curl http://localhost:8000/api/v1/health
```

Configure the frontend to use a browser-accessible API URL or a same-origin reverse proxy. Docker service DNS names are available inside containers, not directly to a user's browser. For production-like static frontend serving, set API configuration at build time or implement runtime configuration.

Stop services:

```bash
docker compose down
```

Do not add `-v` unless intentionally deleting the database volume.

### 14.3 Demo scenario

1. Open the application without a profile and show popularity recommendations.
2. Search for a favorite song that exists in the historical catalog.
3. Show Item-KNN, content-based and hybrid outputs with explanations.
4. Enter multiple seeds or an available genre and show adaptive routing.
5. Show actual model metrics, coverage, and an example of a metadata fallback.
6. Demonstrate API docs and the reproducible Docker setup.

## 15. Team collaboration

Suggested assignments; team members should confirm ownership rather than assume individual names correspond to roles.

| Role | Primary responsibilities | Deliverables |
| --- | --- | --- |
| Member 1 — Data engineering | Data inventory, ingestion, cleaning, EDA, metadata pipeline | Reproducible data artifacts and notebooks |
| Member 2 — Collaborative models | Popularity, Item-KNN, ALS, assist evaluation | Shared model implementations and artifacts |
| Member 3 — Content/hybrid and evaluation | TF-IDF, hybrid ranking, evaluation protocol, ablation | Model comparisons and experiment report |
| Member 4 — Backend | FastAPI, PostgreSQL, migrations, catalog import, integration | API, schema and integration tests |
| Member 5 — Frontend/DevOps | React UI, typed API client, Docker and demo | Usable UI and deployment |

Members 1–3 should share evaluation responsibilities. All members contribute tests, documentation, review and presentation.

### 15.1 Git workflow

```bash
# After the team creates its remote GitHub repository:
git remote add origin <YOUR_REPOSITORY_URL>
git branch -M main
git add README.md
git commit -m "docs: define MusicMatch AI project blueprint"
git push -u origin main

# Example feature workflow
git switch main
git pull --ff-only
git switch -c feat/data-ingestion
# Make changes, run tests and review git diff before committing.
git add <FILES_YOU_CHANGED>
git commit -m "feat(data): implement Last.fm ingestion"
git push -u origin feat/data-ingestion
```

Replace angle-bracket placeholders before executing. If a remote already exists, use `git remote -v` and do not re-add it. Open pull requests against `main`, require review, and keep large datasets and secrets out of Git. Suggested branches: `feat/data-ingestion`, `feat/item-knn`, `feat/als`, `feat/content-hybrid`, `feat/api`, `feat/frontend`, `chore/docker`.

## 16. Risks and success criteria

| Risk | Mitigation |
| --- | --- |
| Historical catalog ends in 2009 | Communicate historical scope; avoid promising current music |
| Missing or inconsistent MBIDs | Audit, conservative name matching, provenance |
| Genre and tag coverage insufficient | Sample early, use artist fallback, report missing coverage |
| API throttling | Deduplicate, throttle, cache, backoff, consider permitted bulk data |
| Memory pressure / sparse matrix size | Chunked ingestion, CSR matrices, bounded neighbors |
| Data leakage | Global chronological cutoffs, training-only counts and tuning |
| Cold start | Popularity, seed-based models, optional ALS fold-in |
| Bias toward popular songs | Compare catalog coverage, long-tail performance and listener-based popularity |
| Inconsistent model scores | Validation-tuned normalized fusion with explicit routing |
| Offline/API mismatch | Versioned artifact manifest, shared package, integration tests |
| Data redistribution restrictions | Cite sources, keep raw data private, review derived artifact terms |

### Quality target — strong academic submission

- [ ] A defensible problem statement and documented dataset limitations.
- [ ] Reproducible data pipeline with useful EDA and quality audits.
- [ ] All five planned model approaches, with mathematical explanations and unit tests.
- [ ] Fair evaluation, cold-start experiments, comparison charts and ablation study.
- [ ] Functional application handling different input combinations and fallback cases.
- [ ] Versioned model exports, database migrations and one documented Docker workflow.
- [ ] Clear team contributions, academic references, final report and demo.

These are recommended quality criteria for aiming at a high academic grade, not an official marking rubric or guarantee of a particular grade. No numerical accuracy target is claimed.

## 17. References and data licensing

1. Project proposal: *Intelligent Music Recommendation System Using Hybrid Filtering*, Team 6, ITC AMS, 26 November 2026 (provided PDF).
2. Òscar Celma, [Last.fm Music Recommendation Dataset](https://zenodo.org/records/6090214), DOI: 10.5281/zenodo.6090214. Read the original data usage terms, credit [Last.fm](https://www.last.fm/), and do not assume commercial use or redistribution is allowed.
3. [MusicBrainz API documentation](https://musicbrainz.org/doc/MusicBrainz_API) and [rate limiting policy](https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting). Check the applicable data license for each enriched field.
4. [GroupLens HetRec 2011](https://grouplens.org/datasets/hetrec-2011/) — optional artist metadata.
5. [Last.fm API](https://www.last.fm/api) — optional, subject to access and usage terms.
6. Hu, Y., Koren, Y., & Volinsky, C. (2008). *Collaborative Filtering for Implicit Feedback Datasets*. IEEE ICDM. [Bibliographic record](https://dblp.org/rec/conf/icdm/HuKV08.html).
7. [Implicit](https://benfred.github.io/implicit/) — implicit-feedback matrix factorization.
8. [Scikit-learn](https://scikit-learn.org/stable/) — nearest neighbors, TF-IDF and similarity tools.
9. [FastAPI](https://fastapi.tiangolo.com/), [React](https://react.dev/), [PostgreSQL](https://www.postgresql.org/docs/), [Docker Compose](https://docs.docker.com/compose/).

Keep code licensing separate from dataset licensing. Confirm terms before publishing the repository or sharing trained artifacts. External sources above support implementation research; the exact metadata coverage, resource requirements, performance and executable deployment are unverified until the team conducts the corresponding experiments.

---

**Next action.** Review the [Step 3.4 chronological splitting evidence](docs/chronological_splitting_report.md). Step 3.4 awaits owner approval; Step 3.5 — User–Item Mappings and Sparse Matrices — will not begin until separately authorized.
