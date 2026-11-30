# Development log — MusicMatch AI

## Project

- **Name:** MusicMatch AI — Intelligent Music Recommendation System Using Hybrid Filtering
- **Blueprint:** `README.md` (Phase 1 document)
- **Current phase:** Phase 2 — Step 2.2 (Python Environment Setup)
- **Step 2.1 status:** Implemented and approved by the project owner
- **Step 2.2 status:** Inspection and compatibility investigation complete; awaiting intermediate approval for dependency installation

## Initial repository audit summary

Read-only inspection performed before Step 2.1 changes:

- Working directory: `D:\I5\Advanced_Programming_for_Data_Science\musicmatch-ai`
- Git branch: `meng`; HEAD: `fdf7584 modify README.md file` (previous commit `2d8aeb0 first commit`)
- Tracked file: `README.md` only
- Untracked items found: `.gitignore` (4 lines), `.env`, `.venv/`, `data/`
- Raw dataset present: `data/raw/lastfm-dataset-1K/` with three files; no raw file tracked by Git
- Earlier audit reported 19,150,868 event lines and ~2.36 GiB size; the line count was not re-measured in Step 2.1
- Earlier environment finding: default Python 3.14.5 pandas import blocked by Windows Application Control; Python 3.12 environment incomplete; `implicit` not installed

No staged files were present and no dataset file was tracked, so no Git index changes were required.

## Step 2.1 objectives

Establish repository protection and the initial directory skeleton without touching data or starting model/application work:

1. Inspect repository state read-only.
2. Create a comprehensive `.gitignore`.
3. Create README §9 directories and trackable `.gitkeep` placeholders.
4. Create `.env.example` with README §10.5 placeholders.
5. Create `docs/dataset_inventory.md` with explicit provenance and pending checks.
6. Create `data/README.md`.
7. Create this development log.
8. Make targeted status updates to `README.md`.

## Changes performed

| File / directory | Change |
| --- | --- |
| `.gitignore` | Extended the existing 4 lines with data, artifact, cache, secret, Node, IDE and OS rules; kept `.env.example`, `data/README.md` and `.gitkeep` trackable. Existing `.env` and `.venv/` were left untouched. |
| `.env.example` | Created with placeholders for all seven variables required by README §10.5. No real credentials were created. |
| `data/README.md` | Created: directory purposes, source, expected raw structure, immutability, no-commit rule, reproduction plan, attribution. |
| `docs/dataset_inventory.md` | Created: publisher-reported facts, Step 2.1 measured file sizes, previous audit findings, schema, usage terms and pending verification table. |
| `docs/development_log.md` | Created with this record. |
| `README.md` | Four targeted edits only: status line, Phase 1 heading, Phase 2 heading, final next-action line. Architecture, algorithms, roadmap and evaluation methodology unchanged. |
| Directory skeleton | Created all README §9 directories; added `.gitkeep` to empty structural directories, including artifact subdirectories. Added no `.gitkeep` to `data/raw/` because it already contains data. |

Dataset files were not moved, deleted, modified, re-downloaded or processed.

## Validation evidence (actual command output)

1. `.gitignore` exists — `Test-Path .gitignore` → `True`
2. Raw TSV is ignored — `git check-ignore -v` → `.gitignore:29:data/raw/*  data/raw/lastfm-dataset-1K/userid-timestamp-artid-artname-traid-traname.tsv`; quiet form exit code `0`
3. No raw dataset files tracked — `git ls-files data` → `(none)`
4. `.env.example` is trackable — `git check-ignore -q` exit code `1`; `git status` → `?? .env.example`. Note: `git check-ignore -v` prints the negation line `!.env.example`, but the final decision is *not ignored*.
5. `data/README.md` is trackable — quiet exit code `1`; `git status` → `?? data/README.md`
6. Required directories — all 18 listed directories returned `True`
7. Documentation files — after creation: `.gitignore`, `.env.example`, `docs/dataset_inventory.md`, `docs/development_log.md`, `data/README.md` all returned `True`
8. `git status --short --untracked-files=all` — `M README.md` plus the intended new documentation and `.gitkeep` files; no dataset files, `.env` or `.venv/` entries. `git diff --stat` → `README.md | 12 ++++++++---- (8 insertions, 4 deletions)`, with a Git warning that LF will be replaced by CRLF when Git next touches the file.
9. Dataset sizes unchanged — `README.txt 2235 bytes`, `userid-profile.tsv 37842 bytes`, `userid-timestamp-artid-artname-traid-traname.tsv 2529193595 bytes`
10. No unrelated application files — top-level entries: `.git`, `.venv`, `artifacts`, `configs`, `data`, `docs`, `ml`, `notebooks`, `packages`, `tests`, `.env`, `.env.example`, `.gitignore`, `README.md`

No commit or push was performed.

## Open technical issues

- Default Python 3.14.5 pandas import fails due to Windows Application Control; Python 3.12 lacks scipy/sklearn/implicit.
- Dataset checksum, event line count re-verification, timestamp range, MBID missingness and encoding audit are still pending.
- MusicBrainz metadata match/coverage experiment has not been performed.
- Group number discrepancy (proposal filename "Team 5" vs cover "Team 6") remains for owner confirmation.
- Existing `.env` contains local values and is ignored; its contents were not read or changed.
- A pre-existing `.venv/` is present and ignored; Step 2.2 must inspect and validate it before any changes.

## Decisions requiring user approval

- Approval of Step 2.1 results and permission to proceed to Step 2.2.
- Choice of Python interpreter and whether to reuse or recreate `.venv/` in Step 2.2.
- Confirmation of group number and proposal PDF availability before submission.
- Later approval for any MusicBrainz API collection, dependency installation or dataset-derived artifact generation.

## Next proposed step

**Step 2.2 — Python Environment Setup:** inspect the existing `.venv/`, select a compatible Python interpreter, define pinned dependencies in `requirements-dev.txt` / `pyproject.toml`, and verify `import pandas, numpy, scipy, sklearn, implicit` without changing system settings.

Step 2.2 is **not** implemented here. Waiting for owner approval before proceeding.

---

## Step 2.2 — inspection, findings and intermediate approval gate

The project owner approved Step 2.1 and authorized Step 2.2 inspection, compatibility
investigation, implementation planning and preparation of project configuration.
Installation, environment replacement and interpreter installation require a separate
explicit approval and have **not** been performed.

### Repository re-check

- Branch `meng`, HEAD `fdf7584`; `README.md` remains the only tracked file.
- `.env` ignored (`git check-ignore -q` exit `0`), `.venv/` ignored (exit `0`), all three raw files ignored (exit `0`); `.env.example` trackable (exit `1`).
- No tracked path matches `.env`, `.venv`, `data/` or credential patterns. Real `.env` values were neither read nor modified.
- No `pyproject.toml`, `requirements-dev.txt`, `scripts/check_environment.py`, environment notebook, environment docs or environment test file exists yet.

### Interpreters detected

| Interpreter | Version | Type | Notes |
| --- | --- | --- | --- |
| `C:\Users\Meng\AppData\Local\Python\pythoncore-3.14-64\python.exe` | 3.14.5 | global, default `python` via WindowsApps | numpy/scipy/pyarrow/matplotlib/pytest OK; pandas blocked |
| `C:\Users\Meng\AppData\Local\Programs\Python\Python312\python.exe` | 3.12.9 | global | pandas 3.0.6 imports and works; most other required packages missing |
| `C:\Users\Meng\AppData\Roaming\uv\python\cpython-3.14.5-windows-x86_64-none\python.exe` | 3.14.5 | uv-managed global | pandas blocked; incomplete packages |
| `C:\Users\Meng\AppData\Roaming\uv\python\cpython-3.12.13-windows-x86_64-none\python.exe` | 3.12.13 | uv-managed global | pandas blocked; incomplete packages |
| `.venv\Scripts\python.exe` | 3.12.9 | project virtual environment | pandas 3.1.1 blocked; numpy/pyarrow/matplotlib/requests/YAML/Jupyter OK; scipy/sklearn/implicit/pytest/ruff missing |

Python 3.11 is not installed (`py -3.11 --version` → "No suitable Python runtime found").
WSL is available (Ubuntu, WSL 2) as a backup, but native Windows now appears viable.

### Existing `.venv`

`pyvenv.cfg` points to the global Python 3.12.9 installation, `include-system-site-packages = false`,
pip 26.3, `pip check` → "No broken requirements found". It is a healthy virtual environment,
but its pandas build is blocked and several mandatory packages are missing.

### Pandas DLL investigation

- Global 3.14.5, pandas 3.0.3: `ImportError: DLL load failed while importing _cyutility / tslib: An Application Control policy has blocked this file.` (two observed import paths)
- Project `.venv` 3.12.9, pandas 3.1.1: `ImportError: DLL load failed while importing ccalendar: An Application Control policy has blocked this file.`
- uv 3.14.5 pandas: `... while importing ops_dispatch: An Application Control policy has blocked this file.`
- uv 3.12.13 pandas: `... while importing strptime: An Application Control policy has blocked this file.`
- Global 3.12.9, pandas 3.0.6: `import pandas` and a DataFrame sum both work.

The failing name is the pandas compiled extension module; Windows did not expose a specific
blocked DLL filename. A read-only attempt to query the Application Control operational event
log failed with "The parameter is incorrect", so no log evidence was obtained. No security
policy, registry, group policy, antivirus or endpoint setting was changed.

### Proposed environment plan (awaiting approval)

Reuse the existing `.venv/` (Python 3.12.9) without deleting or recreating it. Downgrade
pandas to 3.0.6 — the exact version verified working in the same global Python 3.12.9 — and
install the missing packages. A `pip install --dry-run` resolved official wheels for
Windows cp312:

`cloudpickle 3.1.3, implicit 0.7.3, iniconfig 2.3.1, joblib 1.6.0, narwhals 2.29.0, pandas 3.0.6, pluggy 1.7.0, pytest 9.2.0, ruff 0.17.6, scikit-learn 1.9.1, scipy 1.18.1, threadpoolctl 3.8.0, tqdm 4.70.1`

Existing compatible packages retained: numpy 2.5.5, pyarrow 26.0.1, matplotlib 3.11.2,
seaborn 0.13.2, requests 2.34.2, PyYAML 6.0.4, jupyterlab 4.6.6, ipykernel 7.4.0.

Exact proposed install command after approval:

```powershell
.\.venv\Scripts\python.exe -m pip install "pandas==3.0.6" "scipy==1.18.1" "scikit-learn==1.9.1" "implicit==0.7.3" "pytest==9.2.0" "ruff==0.17.6"
```

Expected repository changes after approval: `pyproject.toml`, `requirements-dev.txt`,
`scripts/check_environment.py`, `notebooks/00_environment_check.ipynb`,
`docs/environment_setup.md`, `tests/unit/test_environment.py`, plus targeted updates to
`README.md` and this log. `.venv/`, `.env` and raw data remain untouched by Git.

Remaining risk: pandas 3.0.6 is verified in global Python 3.12.9 but not yet in `.venv`;
if the policy blocks it there too, the fallback is an authorized WSL Ubuntu environment
or owner-assisted policy review. No fallback will be attempted without approval.
