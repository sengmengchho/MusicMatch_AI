# Development log — MusicMatch AI

## Project

- **Name:** MusicMatch AI — Intelligent Music Recommendation System Using Hybrid Filtering
- **Blueprint:** `README.md` (Phase 1 document)
- **Current phase:** Phase 2 — Step 2.2 (Python Environment Setup)
- **Step 2.1 status:** Implemented and approved by the project owner
- **Step 2.2 status:** Completed in the approved WSL 2 Ubuntu 26.04 LTS environment with Python 3.14.4. All acceptance checks pass there. The older Windows `.venv/` remains blocked by Application Control and is preserved for traceability only.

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

### Owner approval for implementation

The project owner reviewed the Tasks A–E report and approved the following on 30 November 2026:

- Tasks A–E inspection, compatibility investigation and plan were reviewed.
- Python 3.12.9 is selected.
- The existing project-local `.venv/` is approved for reuse; it must not be deleted or recreated.
- Dependency installation into that `.venv/` is authorized.
- The pandas-first installation strategy is approved: install and functionally verify `pandas==3.0.6` before installing any other dependency.
- No Python 3.11 or new system-wide interpreter may be installed.
- The existing `.env` and all Last.fm raw data must remain untouched.
- WSL is a backup only and requires separate approval.

Stage A and Stage B installation commands and Tasks F–M are authorized subject to the
mandatory pandas stop condition.

### Step 2.2 implementation results

Implementation plan executed: reuse `.venv`; install pandas first; verify pandas;
install remaining approved binary wheels; create reproducible dependency files,
environment script, smoke tests, notebook and documentation; run validation.

Stage A results (Pandas first):

- Dry run: `Would install pandas-3.0.6`; existing numpy 2.5.5, python-dateutil 4.0.0 and tzdata 2026.6 satisfied the requirements.
- Install: pandas 3.1.1 uninstalled, `Successfully installed pandas-3.0.6`.
- Functional test: `3.0.6` and `{'a': 6}` — PASS.
- `import numpy, pyarrow, seaborn` → `numpy 2.5.5`, `pyarrow 26.0.1`, `seaborn 0.13.2` — PASS.
- `pip check` → `No broken requirements found.` — PASS.

Stage B results (remaining packages):

- Dry run with `--only-binary=:all:` resolved official cp312 Windows wheels for scipy 1.18.1, scikit-learn 1.9.1, implicit 0.7.3, pytest 9.2.0, ruff 0.17.6 and their transitive dependencies.
- Install: `Successfully installed cloudpickle-3.1.3 implicit-0.7.3 iniconfig-2.3.1 joblib-1.6.0 narwhals-2.29.0 pluggy-1.7.0 pytest-9.2.0 ruff-0.17.6 scikit-learn-1.9.1 scipy-1.18.1 threadpoolctl-3.8.0 tqdm-4.70.1`.
- `pip check` → `No broken requirements found.` — PASS.
- Relevant installed versions: numpy 2.5.5, pandas 3.0.6, scipy 1.18.1, pyarrow 26.0.1, scikit-learn 1.9.1, implicit 0.7.3, matplotlib 3.11.2, seaborn 0.13.2, requests 2.34.2, PyYAML 6.0.4, jupyterlab 4.6.6, ipykernel 7.4.0, pytest 9.2.0, ruff 0.17.6.

Blocker observed after Stage B:

- `import numpy` failed: `ImportError: DLL load failed while importing _multiarray_umath: An Application Control policy has blocked this file.`
- This cascaded into pandas, scipy, sklearn, implicit, matplotlib and seaborn import failures.
- scikit-learn also reported `DLL load failed while importing _check_build`; jupyterlab reported `DLL load failed while importing rpds`.
- Global Python 3.12.9 numpy 2.5.4 and global Python 3.14.5 numpy 2.4.6 still import successfully.
- A same-version repair `pip install --force-reinstall --only-binary=:all: numpy==2.5.5` did not restore imports.
- No security setting, policy, registry value or endpoint protection setting was changed.

Validation results after implementation:

| Check | Result | Evidence |
| --- | --- | --- |
| Python version | PASS | `3.12.9` from `.venv\Scripts\python.exe` |
| pip check | PASS | `No broken requirements found.` |
| Required import script | FAIL | `OVERALL: FAIL (7 failed: numpy, pandas, scipy, sklearn, implicit, matplotlib, seaborn)` |
| pytest smoke tests | FAIL | `collected 0 items / 1 error`, numpy import blocked during collection |
| ruff lint | PASS | `All checks passed!` |
| Jupyter kernel registration | PASS | `musicmatch-ai` listed at `.venv/share/jupyter/kernels/musicmatch-ai` |
| Notebook execution | FAIL | `nbclient.exceptions.CellExecutionError` at the NumPy cell with the same Application Control message |
| Clean-environment reproduction | NOT TESTED | No separate temporary environment was created |
| Raw dataset untouched | PASS | event TSV still 2,529,193,595 bytes |
| Credentials/data protected | PASS | `.env`, `.venv`, raw TSV ignored; `.env.example` trackable; no raw files tracked |

Files created in this step: `pyproject.toml`, `requirements-dev.txt`,
`scripts/check_environment.py`, `notebooks/00_environment_check.ipynb`,
`docs/environment_setup.md`, `tests/unit/test_environment.py`.
`README.md` and this log were updated. `.gitignore` needed no change.

Step 2.2 is **PARTIALLY COMPLETED / BLOCKED**: configuration and tooling exist,
but mandatory acceptance criteria requiring successful imports, smoke tests and
notebook execution are not met. The environment is not ready for Step 2.3.

Owner action required: approve either system-administrator remediation for the
Application Control policy or an isolated WSL Ubuntu environment. Do not attempt
a bypass.

Next proposed step after unblocking: **Step 2.3 — Dataset Verification**
(checksum, line-count re-verification, timestamp range and documented inventory
updates). Not implemented here.

---

## Step 2.2-R — WSL recovery inspection and planning

The owner authorized read-only inspection of the existing WSL 2 Ubuntu environment,
provided applicable security policies permit its use. No packages were installed,
no virtual environment was created, no files were moved and no system setting was
changed. No security policy was bypassed.

### Verified WSL findings

- `wsl --status`: default distribution `Ubuntu`, default version `2`.
- `wsl --list --verbose`: `Ubuntu` (Stopped, WSL 2) and `docker-desktop` (Stopped, WSL 2).
- `wsl --version`: WSL `2.7.3.0`, kernel `6.6.114.1-1`, WSLg `1.0.73`, MSRDC `1.2.6676`, Windows `10.0.26300.9974`.
- Ubuntu: `26.04 LTS (Resolute Raccoon)`, codename `resolute`.
- Architecture: `x86_64`.
- Python: `/usr/bin/python3`, `Python 3.14.4`; only `python3` and `python3.14` were found.
- pip: `pip 25.1.1 from /usr/lib/python3/dist-packages/pip (python 3.14)`.
- `python3 -m venv --help`: venv module available.
- Disk: Linux root `/` has `953G` available; Windows `D:\` mounted at `/mnt/d` has `129G` available.
- Memory: `7.4Gi` total, `6.8Gi` available; swap `2.0Gi`.
- Global WSL Python has no project scientific packages installed; only PyYAML was detected as already present.

### Verified repository access from WSL

- Windows project path `D:\I5\Advanced_Programming_for_Data_Science\musicmatch-ai` maps to
  `/mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai`.
- `README.md`, `pyproject.toml`, `requirements-dev.txt`, `scripts/check_environment.py`,
  `tests/unit/test_environment.py`, `notebooks/00_environment_check.ipynb`,
  `docs/development_log.md`, `.gitignore` and `.env.example` are all reachable.
- Dataset sizes from WSL match Windows: `README.txt 2235 bytes`,
  `userid-profile.tsv 37842 bytes`, event TSV `2529193595 bytes`.
- Git branch: `meng`; HEAD `6dabf7c updata`; status matches the Windows view.
- `.env` ignored by `.gitignore:8:.env`; raw event TSV ignored by `.gitignore:29:data/raw/*`;
  `.env.example` is tracked and therefore not ignored; `git ls-files data` lists only
  documentation/placeholder files.

### Verified wheel availability from PyPI metadata

Exact pinned direct versions were checked against PyPI JSON metadata for Linux x86_64:

- CPython 3.14 Linux wheels exist for numpy 2.5.5, pandas 3.0.6, scipy 1.18.1,
  pyarrow 26.0.1, scikit-learn 1.9.1, implicit 0.7.3, matplotlib 3.11.2 and PyYAML 6.0.4.
- Pure-Python wheels exist for seaborn 0.13.2, requests 2.34.2, jupyterlab 4.6.6,
  ipykernel 7.4.0 and pytest 9.2.0.
- ruff 0.17.6 has Linux platform wheels.
- CPython 3.12 Linux wheels also exist for the compiled packages, but Python 3.12 is not
  installed in this WSL distribution.

### Dependency reproducibility finding

`pyproject.toml` is platform-neutral for direct dependencies but currently declares
`requires-python = ">=3.12,<3.13"`, which excludes the available Python 3.14.4.
`requirements-dev.txt` was generated from Windows and contains Windows-only transitive
entries such as `pywinpty==3.1.2`; it should be preserved for Windows traceability but
not reused as the Linux lock. Proposed strategy: keep `pyproject.toml` as the shared
direct-dependency source, widen the supported range after approval, and generate a
separate `requirements-linux.txt` from the Linux environment after implementation.

### Proposed recovery plan (not implemented)

- Keep Windows `.venv/`, `.env`, raw data and all existing Step 2.2 files untouched.
- Use WSL Ubuntu 26.04 on x86_64 with its existing Python 3.14.4.
- Create a dedicated Linux venv outside the Windows mount, proposed path:
  `/home/meng/.venvs/musicmatch-ai-linux`.
- Use the same direct pinned versions from `pyproject.toml`; generate a Linux-specific lock.
- Run the existing Windows-free validation commands from the Linux venv against the
  repository mounted at `/mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai`.
- Register a Linux kernel named `musicmatch-ai-linux` inside the Linux environment.
- No installation, configuration edit, commit or Step 2.3 work was performed.

Step 2.2-R is **INSPECTION COMPLETE / IMPLEMENTATION AWAITING APPROVAL**.

### Owner approval for Linux recovery implementation

On 30 November 2026 the project owner reviewed the Step 2.2-R recovery report and
approved implementation with these conditions:

- WSL development is permitted under the applicable security policies on the owner's computer.
- No security policy may be changed or bypassed.
- No system-wide software may be installed.
- Windows `.venv/`, the real `.env` file and all raw Last.fm files must remain unchanged.
- Step 2.3 must not begin without separate approval.
- Approved environment: Ubuntu 26.04 LTS on WSL 2, `/usr/bin/python3`, Python 3.14.4.
- Approved Linux venv: `/home/meng/.venvs/musicmatch-ai-linux`.
- Approved repository path in WSL: `/mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai`.
- Approved dependency manager: pip.
- Approved Linux lock: `requirements-linux.txt`.
- Approved Jupyter kernel: `musicmatch-ai-linux`, display name `Python (MusicMatch AI Linux)`.
- Preflight re-verification confirmed branch `meng`, HEAD `6dabf7c`, unchanged file sizes,
  unchanged ignore rules, and that the proposed venv path did not exist.

All Tasks A–J are authorized. No commit or push is authorized.

---

## Step 2.2-R — Linux recovery implementation and validation

Implementation was performed on 30 November 2026 under the owner's approved
constraints. No security policy was changed or bypassed, no system-wide packages
were installed, no Windows `.venv/` or `.env` content was modified, and no raw
dataset file was moved, copied, modified or re-downloaded.

### Task A — preflight re-verification

Observed before creating the Linux environment:

- Branch `meng`, HEAD `6dabf7c updata`.
- Git status matched the Windows view: modified `README.md` and
  `docs/development_log.md`, plus the intended untracked Step 2.2 files.
- WSL default distribution `Ubuntu`, WSL version 2; `wsl --version` reported
  `2.7.3.0` and kernel `6.6.114.1-1`.
- `/etc/os-release`: `PRETTY_NAME="Ubuntu 26.04 LTS"`,
  `VERSION_ID="26.04"`, `VERSION_CODENAME=resolute`.
- `/usr/bin/python3` reported Python 3.14.4; architecture `x86_64`.
- Available space: `/` 953G and `/mnt/d` 129G. Available memory 6.8Gi with 2.0Gi swap.
- `/home/meng/.venvs/musicmatch-ai-linux` did not exist.
- Raw file sizes remained `README.txt 2235 bytes`, `userid-profile.tsv 37842 bytes`,
  and `userid-timestamp-artid-artname-traid-traname.tsv 2529193595 bytes`.
- `.env` ignored by `.gitignore:8:.env`; raw event TSV ignored by
  `.gitignore:29:data/raw/*`; `.env.example` tracked and not ignored;
  no raw dataset files tracked.

### Task B — create the approved Linux virtual environment

Command:

```bash
python3 -m venv /home/meng/.venvs/musicmatch-ai-linux
source /home/meng/.venvs/musicmatch-ai-linux/bin/activate
python --version
which python
python -c "import sys; print(sys.prefix != sys.base_prefix)"
```

Exact observed output:

```text
Python 3.14.4
/home/meng/.venvs/musicmatch-ai-linux/bin/python
True
```

The environment is outside the repository and outside the Windows mount.

### Task C — dependency dry run and installation

Dry-run command:

```bash
python -m pip install --dry-run --only-binary=:all: \
  "numpy==2.5.5" "pandas==3.0.6" "scipy==1.18.1" "pyarrow==26.0.1" \
  "scikit-learn==1.9.1" "implicit==0.7.3" "matplotlib==3.11.2" \
  "seaborn==0.13.2" "requests==2.34.2" "PyYAML==6.0.4" \
  "jupyterlab==4.6.6" "ipykernel==7.4.0" \
  "pytest==9.2.0" "ruff==0.17.6"
```

The dry run selected the exact approved versions and official Linux wheels.
Representative resolved wheel names included:

```text
numpy-2.5.5-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl
pandas-3.0.6-cp314-cp314-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl
scipy-1.18.1-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl
pyarrow-26.0.1-cp314-cp314-manylinux_2_28_x86_64.whl
scikit_learn-1.9.1-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl
implicit-0.7.3-cp314-cp314-manylinux2014_x86_64.whl
matplotlib-3.11.2-cp314-cp314-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl
PyYAML-6.0.4-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl
```

No version change or source build was required, so the installation command was
approved to proceed. Installation command:

```bash
python -m pip install --only-binary=:all: \
  "numpy==2.5.5" "pandas==3.0.6" "scipy==1.18.1" "pyarrow==26.0.1" \
  "scikit-learn==1.9.1" "implicit==0.7.3" "matplotlib==3.11.2" \
  "seaborn==0.13.2" "requests==2.34.2" "PyYAML==6.0.4" \
  "jupyterlab==4.6.6" "ipykernel==7.4.0" \
  "pytest==9.2.0" "ruff==0.17.6"
```

Installation completed successfully using cached official binary wheels. No
compilation was performed and pip/setuptools/wheel were not upgraded.

### Task D — environment, dependency, functional and lint validation

`python -m pip check`:

```text
No broken requirements found.
```

`python scripts/check_environment.py`:

```text
Python executable: /home/meng/.venvs/musicmatch-ai-linux/bin/python
Python version: 3.14.4
Virtual environment: YES
sys.prefix: /home/meng/.venvs/musicmatch-ai-linux
Required imports:
PASS numpy: 2.5.5
PASS pandas: 3.0.6
PASS scipy: 1.18.1
PASS pyarrow: 26.0.1
PASS sklearn: 1.9.1
PASS implicit: 0.7.3
PASS matplotlib: 3.11.2
PASS seaborn: 0.13.2
PASS requests: 2.34.2
PASS yaml: 6.0.4
PASS jupyterlab: 4.6.6
PASS ipykernel: 7.4.0
PASS pytest: 9.2.0
PASS ruff: unknown

OVERALL: PASS
```

`ruff` does not expose a module-level `__version__`, so the script correctly
prints `unknown`; the import itself passed.

A separate synthetic functional check exercised NumPy sums, pandas aggregation,
SciPy CSR matrices, scikit-learn cosine similarity and TF-IDF, a PyArrow Parquet
round trip, PyYAML parsing, and a deterministic two-iteration ALS fit/recommend.
Exact final output:

```text
FUNCTIONAL CHECKS: PASS
```

It emitted one informational `implicit` warning recommending
`OPENBLAS_NUM_THREADS=1`; no error or failure occurred.

`python -m pytest tests/unit/test_environment.py -v`:

```text
platform linux -- Python 3.14.4, pytest-9.2.0, pluggy-1.7.0
rootdir: /mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai
configfile: pyproject.toml
collected 8 items

tests/unit/test_environment.py::test_numpy_operations PASSED             [ 12%]
tests/unit/test_environment.py::test_pandas_dataframe PASSED             [ 25%]
tests/unit/test_environment.py::test_scipy_sparse_matrix PASSED          [ 37%]
tests/unit/test_environment.py::test_sklearn_cosine_similarity PASSED    [ 50%]
tests/unit/test_environment.py::test_sklearn_tfidf PASSED                [ 62%]
tests/unit/test_environment.py::test_pyarrow_parquet_roundtrip PASSED    [ 75%]
tests/unit/test_environment.py::test_yaml_configuration_parsing PASSED   [ 87%]
tests/unit/test_environment.py::test_implicit_als_smoke PASSED           [100%]
```

Result: 8 passed, 1 informational OpenBLAS warning.

`python -m ruff check scripts tests/unit/test_environment.py`:

```text
All checks passed!
```

### Task E — Jupyter kernel and notebook execution

Registration command and output:

```bash
python -m ipykernel install --sys-prefix \
  --name musicmatch-ai-linux \
  --display-name "Python (MusicMatch AI Linux)"
python -m jupyter kernelspec list
```

```text
Installed kernelspec musicmatch-ai-linux in /home/meng/.venvs/musicmatch-ai-linux/share/jupyter/kernels/musicmatch-ai-linux
Available kernels:
  musicmatch-ai-linux    /home/meng/.venvs/musicmatch-ai-linux/share/jupyter/kernels/musicmatch-ai-linux
  python3                /home/meng/.venvs/musicmatch-ai-linux/share/jupyter/kernels/python3
```

The registered `kernel.json` points to
`/home/meng/.venvs/musicmatch-ai-linux/bin/python`, uses `-m ipykernel_launcher`,
and has display name `Python (MusicMatch AI Linux)`. It is environment-local
because `--sys-prefix` was used; no user- or system-level kernel was installed.

Notebook execution command:

```bash
python -m jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.kernel_name=musicmatch-ai-linux \
  notebooks/00_environment_check.ipynb
```

Output:

```text
[NbConvertApp] Converting notebook notebooks/00_environment_check.ipynb to notebook
[IPKernelApp] WARNING | Kernel is running over TCP without encryption. All communication (including code and outputs) is sent in plain text and is susceptible to eavesdropping. Use IPC transport or launch with kernel manager-provisioned CurveZMQ keys to enable transport encryption.
[NbConvertApp] Writing 8347 bytes to notebooks/00_environment_check.ipynb
```

The warning is emitted by local nbconvert kernel transport and did not prevent
execution. All eight code cells executed in order (`execution_count` 1–8). The
notebook outputs include:

```text
executable: /home/meng/.venvs/musicmatch-ai-linux/bin/python
version: 3.14.4
in_venv: True
import failures: []
numpy sum: 15
total plays: 10
FINAL ENVIRONMENT VALIDATION SUMMARY
interpreter: /home/meng/.venvs/musicmatch-ai-linux/bin/python
python version: 3.14.4
import failures: []
```

The notebook metadata was set to kernel name `musicmatch-ai-linux`, display name
`Python (MusicMatch AI Linux)`, and Python version 3.14.4. A tqdm/IProgress
notice appeared in the import cell but did not constitute a failure.

### Task F — dependency metadata and Linux lock

- `pyproject.toml`: `requires-python` changed from `>=3.12,<3.13` to
  `>=3.14,<3.15`; Ruff target changed from `py312` to `py314`; comments now
  identify both platform-specific lock files.
- `requirements-linux.txt`: generated from the validated Linux environment with
  `python -m pip freeze > requirements-linux.txt`, then given a header recording
  Python 3.14.4, the Linux platform and pip 25.1.1.
- Verified direct pins in `requirements-linux.txt`: numpy 2.5.5, pandas 3.0.6,
  scipy 1.18.1, pyarrow 26.0.1, scikit-learn 1.9.1, implicit 0.7.3,
  matplotlib 3.11.2, seaborn 0.13.2, requests 2.34.2, PyYAML 6.0.4,
  jupyterlab 4.6.6, ipykernel 7.4.0, pytest 9.2.0 and ruff 0.17.6.
- `requirements-dev.txt` was not modified. It remains the Windows-generated
  traceability lock and must not be installed on Linux.
- Runtime metadata reported Python 3.14.4,
  `Linux-6.6.114.1-microsoft-standard-WSL2-x86_64-with-glibc2.43`, pip 25.1.1.

### Task G — clean-environment reproduction

A fresh temporary venv was created outside the repository at
`/tmp/musicmatch-ai-repro-venv` with `/usr/bin/python3` (Python 3.14.4). It was
populated using:

```bash
python -m pip install --only-binary=:all: -r requirements-linux.txt
```

Observed in the clean environment:

```text
No broken requirements found.
Python executable: /tmp/musicmatch-ai-repro-venv/bin/python
Python version: 3.14.4
Virtual environment: YES
sys.prefix: /tmp/musicmatch-ai-repro-venv
...
OVERALL: PASS
```

The same eight pytest smoke tests passed under the temporary interpreter, with
pytest reporting Python 3.14.4 and `/tmp/musicmatch-ai-repro-venv/bin/python`.
The temporary venv was removed afterwards:

```text
temporary repro venv removed
repro venv path now absent
```

### Task H — documentation updates

- `docs/environment_setup.md` was rewritten for the validated Linux environment,
  including install commands, kernel setup, VS Code WSL guidance, dataset access,
  lock-file policy, verification commands, actual results and remaining limits.
- `README.md` status, badge, structure, prerequisites, §10.3.1, Phase 2 checklist
  and next action were updated to describe the Linux validation and preserve the
  Windows blocker as historical context.
- This log records the recovery implementation and evidence.

### Task I — final validation and protection checks

The main checks were re-run after the metadata and documentation edits:

```text
No broken requirements found.
Python executable: /home/meng/.venvs/musicmatch-ai-linux/bin/python
Python version: 3.14.4
Virtual environment: YES
sys.prefix: /home/meng/.venvs/musicmatch-ai-linux
Required imports:
PASS numpy: 2.5.5
PASS pandas: 3.0.6
PASS scipy: 1.18.1
PASS pyarrow: 26.0.1
PASS sklearn: 1.9.1
PASS implicit: 0.7.3
PASS matplotlib: 3.11.2
PASS seaborn: 0.13.2
PASS requests: 2.34.2
PASS yaml: 6.0.4
PASS jupyterlab: 4.6.6
PASS ipykernel: 7.4.0
PASS pytest: 9.2.0
PASS ruff: unknown

OVERALL: PASS
8 passed, 1 warning in 2.28s
All checks passed!
```

The remaining warning is the known informational OpenBLAS thread-count notice
from `implicit`.

Final parsed metadata output:

```text
requires-python: >=3.14,<3.15
ruff target-version: py314
notebook kernel: musicmatch-ai-linux
notebook display name: Python (MusicMatch AI Linux)
notebook language version: 3.14.4
notebook code cells: 8
notebook execution counts: [1, 2, 3, 4, 5, 6, 7, 8]
notebook import failure outputs: ['import failures: []\n', 'FINAL ENVIRONMENT VALIDATION SUMMARY\ninterpreter: /home/meng/.venvs/musicmatch-ai-linux/bin/python\npython version: 3.14.4\nimport failures: []\n']
temporary repro venv absent
Available kernels:
  musicmatch-ai-linux    /home/meng/.venvs/musicmatch-ai-linux/share/jupyter/kernels/musicmatch-ai-linux
  python3                /home/meng/.venvs/musicmatch-ai-linux/share/jupyter/kernels/python3
```

All 14 direct pins were present in `requirements-linux.txt`:

```text
implicit==0.7.3
ipykernel==7.4.0
jupyterlab==4.6.6
matplotlib==3.11.2
numpy==2.5.5
pandas==3.0.6
pyarrow==26.0.1
pytest==9.2.0
PyYAML==6.0.4
requests==2.34.2
ruff==0.17.6
scikit-learn==1.9.1
scipy==1.18.1
seaborn==0.13.2
```

Final Windows-side protection checks:

```text
 M README.md
 M docs/development_log.md
?? docs/environment_setup.md
?? notebooks/00_environment_check.ipynb
?? pyproject.toml
?? requirements-dev.txt
?? requirements-linux.txt
?? scripts/
?? tests/unit/test_environment.py
tracked data files:
data/README.md
data/interim/.gitkeep
data/metadata/.gitkeep
data/processed/.gitkeep
raw file sizes:
README.txt 2235 bytes
userid-profile.tsv 37842 bytes
userid-timestamp-artid-artname-traid-traname.tsv 2529193595 bytes
ignore checks:
.gitignore:8:.env	.env
.gitignore:29:data/raw/*	data/raw/lastfm-dataset-1K/userid-timestamp-artid-artname-traid-traname.tsv
env.example ignore exit: 1
Windows venv:
True
Python 3.12.9
```

`git diff --check` produced no whitespace errors, only the pre-existing CRLF
normalization warnings. `git diff --cached --name-only` was empty. Final WSL
checks confirmed branch `meng`, HEAD `6dabf7c`, the same raw sizes and ignore
rules, no tracked raw files, no staged files, and that the temporary repro venv
was absent.

### Task J — final status

Step 2.2 is **COMPLETE on the approved Linux environment**. Step 2.3 has not
started. No commit, push, security-policy change, system-wide installation,
Windows `.venv/` change, `.env` read or raw dataset change was performed.

Waiting for owner approval before Step 2.3.

---

## Step 2.3 — Dataset Verification

### Owner authorization and scope

The project owner approved Step 2.1, Step 2.2 and Step 2.2-R, then explicitly
authorized **Step 2.3 only** on 30 November 2026. The approved scope covers source
and provenance verification, local inventory, checksums, record counting, basic
structure, bounded sample inspection, reusable tooling, automated tests, a
machine-readable report and documentation.

No Step 2.4 notebook, data cleaning, full EDA, missing-value/full timestamp/duplicate
analysis, MusicBrainz collection, Parquet conversion, splitting, feature
engineering or model work was performed. Step 2.4 is not started.

### Implementation decisions

- All Python commands used the approved WSL venv
  `/home/meng/.venvs/musicmatch-ai-linux` with Python 3.14.4. The blocked Windows
  `.venv/` was not used.
- No dependency was installed, upgraded or removed; `pyproject.toml`,
  `requirements-linux.txt` and `requirements-dev.txt` were not modified.
- `ml/data_collection/verify_dataset.py` uses only the standard library.
- MD5 and SHA-256 are updated from the same bounded binary reads. The listening
  events file is hashed, counted and sampled in **one** streaming pass to avoid a
  second 2.36 GiB read.
- A physical record is one line yielded by binary iteration, including an
  unterminated final record. Line endings are stripped only for field counting.
  A blank record contains no non-whitespace bytes after line endings are removed.
- Unique users are counted as distinct first-field byte values among six-field
  records; the set remained small (992 values).
- Sample findings are explicitly sample-only and are never presented as full
  dataset percentages or ranges.
- No extra `__init__.py` files were needed: Python namespace packages allow
  `python -m ml.data_collection.verify_dataset` from the repository root.
- The JSON report path is validated so it cannot point inside `data/raw/` or
  overwrite any required raw file.

### Files created and modified

| File | Action |
| --- | --- |
| `ml/data_collection/verify_dataset.py` | Created reusable streaming CLI verifier |
| `tests/unit/test_dataset_verification.py` | Created 22 deterministic synthetic unit tests |
| `artifacts/metrics/dataset_verification.json` | Generated by the verifier; ignored by Git |
| `docs/dataset_inventory.md` | Rewritten with publisher facts, actual measurements and limitations |
| `docs/development_log.md` | This Step 2.3 record appended |
| `README.md` | Status and verification-command updates added |

### Task A — preflight results

```text
Python 3.14.4
/home/meng/.venvs/musicmatch-ai-linux/bin/python
No broken requirements found.
repository: /mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai
git branch: meng
git HEAD: 6dabf7c
```

Repository status showed the expected Step 2.2 changes only. Ignore checks
confirmed:

```text
.gitignore:8:.env    .env
.gitignore:29:data/raw/*    data/raw/lastfm-dataset-1K/userid-timestamp-artid-artname-traid-traname.tsv
.env.example ignored: no
tracked data/raw files: (none)
```

`backend/` and `frontend/` were absent, so no unexpected application files were
found or modified. The real `.env` was not read.

### Task B — provenance

The Zenodo record `https://zenodo.org/records/6090214` was retrieved and checked
against the local `README.txt`. Both identify Òscar Celma, Last.fm API
`user.getRecentTracks` collection, the same event/profile MD5 references,
19,150,868 event lines, 992 users and non-commercial use with Last.fm
attribution. Zenodo labels the license "Other (Non-Commercial)" and the record as
version 1.2 / 1 March 2010; the local 1K README says version 1.0 / March 2010.
The archive MD5 `a79a6808f54f73354789a9fb02cb1e41` was recorded as publisher
information but was not verified because no local archive exists. Nothing was
downloaded.

### Task C — local inventory

All three expected files existed, were regular files and were readable. Sizes
matched the previous local measurements exactly: 2,235; 37,842 and
2,529,193,595 bytes. No raw file was moved, copied or modified.

### Task D — integrity

One bounded-memory Python scan calculated both digests for each file:

| File | Local MD5 | Reference | Result | Local SHA-256 |
| --- | --- | --- | --- | --- |
| events TSV | `64747b21563e3d2aa95751e0ddc46b68` | `64747b21563e3d2aa95751e0ddc46b68` | MATCH | `529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a` |
| profile TSV | `c53608b6b445db201098c1489ea497df` | `c53608b6b445db201098c1489ea497df` | MATCH | `b1a739ee14c1974d54a9073a1a37955bcfc9be31f29063ad8303de5c40d58fa3` |
| README | `68c0b098a0dce45d7508a6a3e12a55ca` | none | REFERENCE_NOT_AVAILABLE | `e8c2df7a15463249b9712c76fe88f012f62b88de01a9570b8f5bef1fd22b0b73` |

Independent `md5sum` and `sha256sum` runs produced identical digests. SHA-256 is
recorded only as a local baseline; no publisher SHA-256 was claimed.

### Task E — record count and structure

```text
total_records = 19,150,868
blank_records = 0
valid_six_field_records = 19,150,868
too_few_field_records = 0
too_many_field_records = 0
unique_users = 992
accounting_invariant_passed = true
```

`wc -l` also reported `19,150,868`, and the file's final byte was `0x0A`, so the
physical-record convention and newline count agree. No malformed field-count
records were found.

### Task F — schema and bounded sample

The event column order was verified against the source documentation:
`user_id`, `timestamp`, `artist_mbid`, `artist_name`, `track_mbid`, `track_name`.
No header row was observed in the events file.

Sample results for the first 10,000 records:

```text
structurally valid: 10000/10000
strict UTF-8 decode failures: 0
timestamp format tested: %Y-%m-%dT%H:%M:%SZ
timestamp parse failures: 0
blank artist_mbid: 858
blank track_mbid: 2871
possible mojibake-marker records: 3
bounded line numbers: 2076, 2090, 2216
```

These are sample-only observations. No text was repaired and no full-dataset
missing-value rate was inferred.

The profile file contained 993 five-field records: one header
(`#id`, `gender`, `age`, `country`, `registered`) plus 992 data records. The
header inspection was initially logged as a warning; the verifier was updated to
record a detected header as a PASS observation because the task asks only to
determine whether one exists. No individual demographic record was displayed.

### Task G — reusable verifier

`ml/data_collection/verify_dataset.py` exposes testable functions for checksum
calculation, comparison, event/profile scanning, sample inspection, report
generation, path safety and CLI orchestration. It supports configurable project
root, data directory, report path, sample size and expected/injected values. It
returns exit code 0 on PASS, 1 on a mandatory failure and 2 on invalid arguments
or unsafe output paths. No raw file is written.

### Task H — machine-readable report

`artifacts/metrics/dataset_verification.json` was generated by the script. It
contains the schema version, UTC timestamp, provenance, script version and Git
revision, publisher statistics, expected values used, file inventory, all local
MD5/SHA-256 values, reference comparisons, full counts, unique users, sample
findings, checks, warnings, failed checks, duration and overall status. The
artifact is ignored by `.gitignore:42:artifacts/metrics/*`.

### Task I — automated tests

`tests/unit/test_dataset_verification.py` contains 22 deterministic tests using
small synthetic TSV files and pytest temporary directories. Coverage includes
known MD5/SHA-256 digests, correct/incorrect/missing comparisons, physical record
counts, missing final newline, CRLF, blanks, too-few/too-many fields, empty
MBIDs, UTF-8 success/failure, UTC timestamp success/failure, profile structure,
bounded sampling, missing files, JSON generation, unsafe output rejection and
exit-code behavior.

Initial run:

```text
collected 22 items
22 passed in 0.42s
```

Full unit suite:

```text
collected 30 items
30 passed, 1 warning in 3.52s
```

The single warning is the known informational OpenBLAS thread-count notice from
the pre-existing ALS environment test.

### Task J — real-dataset verification

Command:

```bash
source /home/meng/.venvs/musicmatch-ai-linux/bin/activate
python -m ml.data_collection.verify_dataset \
  --data-dir data/raw/lastfm-dataset-1K \
  --output artifacts/metrics/dataset_verification.json
```

Result:

```text
[PASS] MD5 integrity: events: MATCH
[PASS] MD5 integrity: profile: MATCH
[PASS] publisher event count: measured 19,150,868 records
[PASS] event-record accounting invariant
[PASS] all full-file records had exactly six fields
[PASS] unique-user recount: measured 992
[INFO] elapsed: 68.514 seconds
OVERALL: PASS
exit code: 0
```

The generated report was checked and its counts agreed with console output. The
two warnings were: no publisher MD5 reference for `README.txt`, and three
possible mojibake-marker records in the 10,000-record sample. Neither is a
mandatory failure and no integrity check failed.

### Task K — documentation

`docs/dataset_inventory.md` now contains a source/citation section, usage
restrictions, a four-way distinction between publisher facts/previous/new
measurements/unverified items, expected-versus-actual tables, exact checksums,
full structural results, sample-only findings and remaining Step 2.4/2.5 work.
`README.md` status and setup information was updated without changing project
scope, architecture or algorithms.

### Task L — final validation and protection checks

Final approved-environment checks:

```text
No broken requirements found.
Python executable: /home/meng/.venvs/musicmatch-ai-linux/bin/python
Python version: 3.14.4
Virtual environment: YES
sys.prefix: /home/meng/.venvs/musicmatch-ai-linux
... (14/14 required imports)
OVERALL: PASS

collected 30 items
30 passed, 1 warning in 2.25s
All checks passed!
git diff --check: no errors
```

The single pytest warning remains the informational OpenBLAS thread-count notice
from the pre-existing ALS environment test.

Generated report validation:

```text
json valid: True
schema: 1.0
overall: PASS
failed checks: []
total records: 19150868
invariant: True
md5 events: MATCH
md5 profile: MATCH
sha256 events: 529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a
```

The report was generated twice after the verifier refinement; both runs produced
identical digests and counts. The final run took 68.514 seconds.

Independent standard-tool cross-checks:

```text
md5sum/sha256sum: identical to the Python verifier for all three files
wc -l: 19150868
final byte of events file: b'\n'
```

Protection results:

```text
raw sizes:
README.txt 2235 bytes
userid-profile.tsv 37842 bytes
userid-timestamp-artid-artname-traid-traname.tsv 2529193595 bytes

.gitignore:8:.env    .env
.gitignore:29:data/raw/*    data/raw/lastfm-dataset-1K/userid-timestamp-artid-artname-traid-traname.tsv
.gitignore:42:artifacts/metrics/*    artifacts/metrics/dataset_verification.json
tracked raw files: (none)
Windows .venv exists: True
Windows .venv Python: 3.12.9
backend exists: False
frontend exists: False
```

No raw file, `.env`, Windows `.venv`, dependency lock, backend or frontend was
modified. No unnecessary dependency was introduced. No commit or push was made.

### Final status

Step 2.3 is **COMPLETED**: all 18 acceptance criteria are satisfied, the overall
verification status is `PASS`, and the original dataset is intact and ready for
**exploratory analysis only**. It is not cleaned, split or ready for training.

Next proposed step: **Step 2.4 — Dataset Exploration Notebook**, after separate
owner approval.

## Step 2.4 — Dataset Exploration Notebook

### Owner authorization and scope

The project owner approved Steps 2.1, 2.2, 2.2-R and 2.3, then explicitly
authorized **Step 2.4 only** on 1 December 2026. The approved scope covers a
read-only, bounded, reproducible exploration notebook with beginner-friendly
Markdown, formulas, synthetic examples, measured outputs, interpretations and at
least 12 analytical visualizations; a reusable helper; unit tests; a machine-
readable JSON report; and documentation. Step 2.5 requires separate approval.

No cleaning, deduplication, encoding repair, imputation, permanent ID resolution,
production mapping, filtering, Parquet conversion, real train/validation/test
split, MusicBrainz collection, model training or production preprocessing was
performed. Step 2.5 is not started.

### Implementation decisions

- All Python and notebook commands used the approved WSL venv
  `/home/meng/.venvs/musicmatch-ai-linux` with Python 3.14.4. The blocked Windows
  `.venv/` was not used.
- No dependency was installed, upgraded or removed; `pyproject.toml`,
  `requirements-linux.txt` and `requirements-dev.txt` were not modified.
- Sampling is a uniform random draw of physical record positions **without
  replacement**, seeded with `RANDOM_SEED = 42`, from the verified range of
  19,150,868 records. `SAMPLE_SIZE = 100,000`.
- `random.Random(42).sample(range(N), n)` produces the plan; positions are sorted
  ascending so a **single** streaming pass can retain only the selected records.
- The sample is never persisted. The raw file is opened read-only and only
  selected positions are decoded and kept.
- Decoding is strict UTF-8. Decode failures and six-field parse failures are
  counted, reported and excluded; rejected positions are never replaced.
- The pass asserts the observed physical-record count equals the verified total
  and that the file size/mtime did not change during the read.
- The sample fingerprint is SHA-256 over each selected record's 8-byte big-endian
  position plus its line-ending-stripped original bytes, in ascending order. It
  identifies the selected sample for reproducibility; it is not a full-file
  integrity replacement.
- Missing means null **or** blank after trimming whitespace. Empty MBIDs are kept
  as empty strings, not converted to nulls, so raw states remain distinguishable.
- The provisional item key is the exact `(artist_name, track_name)` pair, both
  nonblank, joined by U+0001 so `("A B","C")` and `("A","B C")` stay distinct.
  This is exploratory only and is **not** a permanent identity.
- Artist and track labels in the notebook and figures are anonymised rank labels,
  not real names, to respect the dataset's non-commercial terms and to keep
  tracked outputs free of redistributed catalogue content. No user IDs or
  demographic values are shown.
- `.gitignore` gained a narrow `artifacts/figures/*` rule (plus a `.gitkeep`
  exception) because figures were previously not ignored.
- `ml.data_collection` works as a namespace package; no `__init__.py` was added.
- The notebook resolves the repository root by walking upward until
  `pyproject.toml` and `ml/` are found, so it runs from either the repo root or
  `notebooks/`.

### Files created and modified

| File | Action |
| --- | --- |
| `ml/data_collection/explore_dataset.py` | Created reusable sampling/exploration helper and CLI |
| `tests/unit/test_dataset_exploration.py` | Created 23 deterministic synthetic unit tests |
| `notebooks/01_dataset_exploration.ipynb` | Created 18-section notebook, executed in place |
| `artifacts/metrics/dataset_exploration.json` | Generated by the notebook; ignored by Git |
| `artifacts/metrics/dataset_exploration_reproducibility.json` | CLI reproducibility pass; ignored by Git |
| `artifacts/figures/exploration/` | 13 generated PNG figures; ignored by Git |
| `artifacts/figures/.gitkeep` | Keeps the ignored figure directory |
| `.gitignore` | Added `artifacts/figures/*` and `.gitkeep` exception |
| `docs/dataset_exploration_summary.md` | Created exploration summary |
| `docs/dataset_inventory.md` | Added Step 2.4 sample-level section, preserved Step 2.3 evidence |
| `docs/development_log.md` | This Step 2.4 record appended |
| `README.md` | Status, notebook command and progress updates |

### Task A — preflight

```text
Python 3.14.4
/home/meng/.venvs/musicmatch-ai-linux/bin/python
pip check: No broken requirements found.
scripts/check_environment.py: OVERALL PASS
verification report: overall PASS, failed_checks []
git branch: meng
git HEAD: 6dabf7c
```

### Task B — reusable helper

`ml/data_collection/explore_dataset.py` implements `make_sampling_plan`,
`stream_sample`, `build_sample_dataframe`, `missing_value_table`,
`user_activity_stats`, `make_provisional_items`, `value_counts_summary`,
`cumulative_coverage`, `coverage_curve`, `matrix_stats`, `parse_utc_timestamps`,
`count_text_anomalies`, JSON-safe serialization, path validation and a CLI. It
reuses `EVENT_COLUMNS`, `EVENT_FILENAME`, `PUBLISHER_EVENT_LINES`, `REQUIRED_FILES`
and `validate_output_path` from the Step 2.3 verifier.

### Task C — notebook

`notebooks/01_dataset_exploration.ipynb` has 18 mandatory sections (01 Introduction
through 18 Findings) and 36 executed code cells. It uses the
`musicmatch-ai-linux` kernel, resolves the repo root robustly, and contains
beginner-friendly Markdown, LaTeX formulas, synthetic examples and interpretations.
It produced 13 figures: 12 analytical charts plus one synthetic user–item heatmap.

Key measured sample results:

```text
requested / selected / analyzable: 100000 / 100000 / 100000
decode failures / malformed / excluded: 0 / 0 / 0
observed full-file records: 19150868
sample fingerprint: dc4351758234ebcf4321c8ed64302b5c1e3b27d4d3387b49afb4b184f191d14d
distinct sampled listeners: 958
distinct exact artist names: 19905
distinct nonblank artist MBIDs: 17463
distinct nonblank track MBIDs: 62301
distinct provisional items: 72879
events per user median / mean / max: 63.5 / 104.38 / 927
blank artist_mbid: 3183 (3.183%)
blank track_mbid: 11338 (11.338%)
possible mojibake values: 9
earliest / latest valid UTC: 2005-02-14T02:48:23+00:00 / 2009-06-19T18:06:06+00:00
distinct observed user-item pairs: 94533
matrix density / sparsity: 0.001354 / 0.998646
overall exploration status: PASS (12/12 checks)
```

A provenance discrepancy was recorded: the local README documents collection
"till May, 5th 2009", but sampled events extend to 19 June 2009. The notebook
presents the documented end as approximate rather than repeating the README claim.

### Task D — automated tests

`tests/unit/test_dataset_exploration.py` contains 23 tests using only small
synthetic fixtures; the real 2.36 GiB file is never opened. Coverage includes
determinism, without-replacement sampling, size validation, bounds, strict UTF-8
failure accounting, preserved empty MBIDs, malformed field counts, unexpected
totals, missing-rate arithmetic, provisional-identity separation, missing-identity
exclusion, repeated-event pair collapse, density/sparsity, zero-dimension safety,
cumulative coverage, UTC parsing with invalid values, JSON-safe serialization,
raw-path protection, fingerprint determinism and excluded-record accounting.

### Task E — reproducibility and scans

Step 2.4 validation used **three** full-file streaming scans:

1. First notebook execution.
2. A separate CLI pass producing
   `artifacts/metrics/dataset_exploration_reproducibility.json`.
3. A final notebook re-execution after correcting the temporal-provenance
   narrative.

All three scans observed 19,150,868 records and produced the identical fingerprint
`dc4351758234ebcf4321c8ed64302b5c1e3b27d4d3387b49afb4b184f191d14d`.

### Task F — validation

```text
pytest tests/ -q: 53 passed (30 pre-existing + 23 new), 1 OpenBLAS warning
ruff check .: All checks passed!
nbconvert execute (timeout 900): 36 code cells, 0 errors
JSON report: valid, overall PASS, all 12 checks true
figures: 13 PNG present under artifacts/figures/exploration/
```

`ruff format` is not an enforced gate in this repository (several pre-existing
files are also unformatted), so it was not applied to avoid unrelated churn; lint
(`ruff check`) passes.

### Task G — protection checks

- Raw dataset files were not modified; sizes and Step 2.3 digests remain the
  reference.
- `.env` was never read; no credentials or secrets were accessed.
- No dependency, lock file, backend or frontend was changed.
- The JSON report and figures live under `artifacts/`, which is Git-ignored
  (`artifacts/metrics/*`, `artifacts/figures/*`).
- No commit or push was made.

### Final status

Step 2.4 is **COMPLETED**: all acceptance criteria are satisfied, the notebook
executes start-to-finish with overall exploration status `PASS`, the full unit
suite passes (53 tests) and Ruff passes. The dataset remains intact and is ready
for the **Step 2.5 full quality audit**, not for training or preprocessing.

Next proposed step: **Step 2.5 — Full Dataset Quality Audit**, after separate
owner approval.

---

## Step 2.5 — Full Dataset Quality Audit (1 December 2026)

### Scope and constraints respected

Step 2.5 performed a **read-only, full-file quality audit** of all 19,150,868
Last.fm events. It did not modify, clean, deduplicate, repair, impute, filter or
split the raw data; did not create a processed dataset or production identifier
mapping; did not collect MusicBrainz metadata; and did not train a model. All
generated reports and figures live under Git-ignored `artifacts/` paths. No
commit or push was made and `.env` was never read.

### Implementation

- `ml/data_collection/audit_dataset.py` — reusable streaming audit module and CLI.
  One pass over the full file with ten preallocated numeric buffers (eight
  `int64` hash buffers plus two `int32` original-line buffers) and bounded
  dictionaries. It tracks record accounting, per-column missing/invalid values,
  MBID syntax, timestamps, encoding anomalies, duplicate candidates, identity
  consistency, catalog cardinality, activity distributions and matrix
  density/sparsity. Counts are classified as exact or hash-based; hash candidates
  are confirmed by byte-level re-reads, and a model-based collision upper bound
  is reported.
- `tests/unit/test_dataset_audit.py` — 46 deterministic tests using only small
  synthetic fixtures. The real 2.36 GiB file is never opened.
- `notebooks/02_dataset_quality_audit.ipynb` — 18-section notebook with 28 code
  cells, executed start-to-finish from the `musicmatch-ai-linux` kernel. It reads
  the generated JSON, explains every measurement, draws 12 figures and asserts
  agreement with the report.
- `docs/dataset_quality_report.md` — full evidence, limitations and candidate
  (not applied) preprocessing strategies.

### Full-dataset measured results

```text
overall audit status: PASS (13/13 checks)
total physical / valid records: 19150868 / 19150868
blank / decode failures / malformed: 0 / 0 / 0
obs equal documented total: True
blank artist_mbid: 602166 (3.1443%)
blank track_mbid: 2168588 (11.3237%)
invalid-format MBIDs: 0
valid / invalid / blank timestamps: 19150868 / 0 / 0
timestamp range: 2005-02-14T00:00:07Z .. 2013-09-29T18:32:04Z
events after documented end (2009-05-05): 153473
  May 6-31 2009: 97874; June 2009: 55597; 2010: 1; 2013: 1
non-ascii / mojibake / control / replacement: 1154408 / 3693 / 1526 / 80
confirmed exact duplicate records: 1; confirmed repeated U-I-T candidates: 2
distinct users: 992 (published 992)
distinct provisional items: 1500661
distinct observed user-item pairs: 4618291
matrix density / sparsity: 0.0031023 / 0.9968977
top 10% items coverage: 71.1604%
elapsed / peak RSS: 343.837 s / 2700412 KB
hash collision upper bound: 9.94e-06; Poisson context: 9.94e-06
```

The README's "till May, 5th 2009" statement is approximate: continuous coverage
runs through June 2009, with two isolated records in August 2010 and September
2013. This is recorded as a provenance observation, not a correction.

### Files created and modified

| File | Action |
| --- | --- |
| `ml/data_collection/audit_dataset.py` | Created streaming audit helper and CLI |
| `tests/unit/test_dataset_audit.py` | Created 46 deterministic synthetic unit tests |
| `notebooks/02_dataset_quality_audit.ipynb` | Created 18-section notebook, executed in place |
| `artifacts/metrics/dataset_quality_audit.json` | Generated by the CLI; ignored by Git |
| `artifacts/figures/quality_audit/` | 12 generated PNG figures; ignored by Git |
| `docs/dataset_quality_report.md` | Created full quality report |
| `docs/dataset_inventory.md` | Added Step 2.5 section; resolved pending items |
| `docs/development_log.md` | This Step 2.5 record appended |
| `README.md` | Status, Step 2.5 command and progress updates |

### Validation

```text
Python: 3.14.4 (/home/meng/.venvs/musicmatch-ai-linux)
pip check: No broken requirements found.
scripts/check_environment.py: OVERALL PASS
pytest tests/ -q: 99 passed, 1 OpenBLAS warning (53 pre-existing + 46 audit tests)
ruff check .: All checks passed!
git diff --check: clean
nbconvert execute: 28 code cells, 0 errors
JSON report: valid, overall PASS, all 13 checks true
figures: 12 PNG under artifacts/figures/quality_audit/
notebook agreement: PASS (18/18 assertions)
raw integrity: SHA-256 529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a (matches Step 2.3 baseline)
```

Generated JSON and figures remain Git-ignored. No raw file, dependency, lock file,
backend or frontend was changed, and no commit or push was made.

### Final status

Step 2.5 is **COMPLETED**: all acceptance criteria are satisfied, the full unit
suite passes (99 tests), Ruff passes, the notebook executes start-to-finish and
agrees with the JSON, and the raw dataset hash matches the Step 2.3 baseline.

At that point, the next proposed step was **Step 2.6 — MusicBrainz Metadata
Pilot**, after separate owner approval; it had not started then.

### Step 2.5 hash-counting verification and correction

An independent byte-level verification was performed before granting the
counting clarification. It exposed an implementation defect, not a dataset
discrepancy: the first confirmation pass looked up duplicate line numbers after
the in-place sort had already destroyed their alignment with hash positions.
Duplicate *counts* were unchanged, but the confirmation details were wrong.

Corrections applied:

- `ml/data_collection/audit_dataset.py` now locates duplicate candidates **before**
  sorting, then confirms only those original line numbers byte-for-byte. No field
  values or listener identifiers are emitted.
- The collision probability is reported as the model-based union-bound **upper
  bound** `n(n-1)/2^65`; the Poisson approximation is labelled as context and is
  slightly below the bound but marginally above the exact probability.
- `metrics.measurement_exactness` explicitly classifies exact versus hash-based
  figures. Hash-based values are exact for stored 64-bit values only.
- `tests/unit/test_dataset_audit.py` gained a regression test with interleaved
  records so a future sort/confirmation misalignment cannot pass silently.
- The JSON, notebook and documentation were regenerated/updated from the
  corrected audit. The notebook now has 28 executed code cells and 18/18
  agreement assertions.

Final regenerated audit: `2026-12-01T10:19:26Z`, overall `PASS`, 13/13 checks,
confirmed 1 exact duplicate record and 2 repeated user–item–timestamp candidates.
One repeated group is byte-identical; the other differs only in `track_mbid`.
Performance: 343.837 s, 55,697.6 records/s, peak RSS 2,700,412 KB, 10 buffers.
Full validation: 99 tests passed, Ruff clean, `pip check` clean, environment PASS,
`git diff --check` clean, notebook 28/28 cells with 0 errors, 12 figures, raw
SHA-256 unchanged.

Step 2.6 was blocked at that point until a real MusicBrainz User-Agent contact
was configured. The following section records its later completion.

---

## Step 2.6 — MusicBrainz Metadata Pilot (1 December 2026)

### Owner authorization and scope

The project owner confirmed that a real MusicBrainz contact was configured in the
local, Git-ignored `.env`, loaded `MUSICBRAINZ_USER_AGENT` securely without
displaying it, and authorized continuation with Step 2.6. The approved scope was
300 distinct nonblank recording MBIDs with seed 42 across popular, medium and
long-tail strata, plus 30 distinct artist–track pairs without track MBIDs. The
owner required an immediate stop for any significant discrepancy or new blocker.

### Implementation

- `ml/data_collection/musicbrainz_client.py` — reusable JSON client with secure
  environment/`.env` loading, meaningful User-Agent validation, 1.1 s minimum
  network interval, 5 s / 15 s timeouts, four bounded attempts, exponential
  backoff capped at 30 s, `Retry-After` parsing, redirect recording, and a
  persistent content-addressed response cache.
- `ml/data_collection/metadata_pilot.py` — read-only streaming scanner,
  deterministic stratified sampler, recording lookups, conservative search
  classifier, explicit denominators, request accounting, contact-secrecy check
  and JSON reporter. Original and resolved MBIDs are separate; provisional
  assignments remain null.
- `tests/unit/test_musicbrainz_client.py` — 14 mocked tests: secure contact
  handling, placeholder rejection, cache persistence, throttling, `Retry-After`,
  network failure backoff, rate-limit exhaustion, redirects and per-hop
  throttling, 404 non-caching, non-JSON rejection, headers/timeouts, helper
  parameters and missing metadata.
- `tests/unit/test_metadata_pilot.py` — 17 mocked tests: read-only scanning,
  deterministic sampling, query escaping, text normalisation, original/resolved
  separation, missing fields, high-confidence/ambiguous/unmatched
  classification, reported errors, explicit denominators, per-stratum coverage,
  population weighting, request reconciliation, capacity planning and contact
  refusal.
- `notebooks/03_musicbrainz_metadata_pilot.ipynb` — 39-cell, 18-code-cell
  interpretation notebook with 11 figures and 30 JSON-agreement assertions.
- `docs/musicbrainz_metadata_report.md` — 17-section evidence report.

### Preflight and responsible usage

`.env` existed, contained the key, had no placeholder, and matched the expected
`MusicMatchAI/<version> (contact)` shape; only booleans were printed. Git ignored
`.env`, the metadata cache and generated artifacts. One compliant connectivity
check returned HTTP 200 with one network request. Official MusicBrainz
documentation was checked for User-Agent requirements, free non-commercial use,
one-request-per-second throttling, JSON format, attribution and the CC0 / CC
BY-NC-SA 3.0 data licence split.

### Measured results

```text
overall status: PASS (16/16 checks)
report timestamp: 2026-12-01T10:40:31.217486Z
raw SHA-256: 529b8f83aadabdead189de06d816e213557221b92cb43c46f25840e07ef3399a
physical / valid / malformed records: 19150868 / 19150868 / 0
nonblank / blank track MBID events: 16982280 / 2168588
distinct track MBID pool: 961416
distinct blank-MBID pairs: 543791
strata denominators: 9615 / 86528 / 865273
requested / found / not_found / error: 300 / 299 / 1 / 0
lookup success rate of requested: 99.666667%
among found title / artist: 299 / 299 (100% each)
among found duration: 296 (98.996656%)
among found genres / tags: 200 (66.889632%) / 206 (68.896321%)
per-stratum genres (popular / medium / long tail): 94 / 62 / 44
per-stratum tags (popular / medium / long tail): 94 / 65 / 47
weighted lookup success / genres / tags of pool: 99.91% / 46.12% / 49.09%
redirected and resolved-MBID-changed lookups: 41
search high-confidence / ambiguous / unmatched / error: 6 / 5 / 19 / 0
live network requests / cache hits / retry wait: 426 / 0 / 96.0 s
minimum live wire requests (426 + 41 redirect hops): 467
cache-replay network requests / cache hits / retry wait: 1 / 329 / 0.0 s
```

The final cache replay showed 329 cache hits and one network request. That request
was the intentionally uncached `not_found` lookup; an earlier replay made two
attempts because the same lookup also consumed one bounded retry. No successful
cached metadata response was refetched. Substantive payloads were identical after
excluding generated timestamps, accounting fields, per-request flags and the
live-only redirect observation.

### Validation

```text
pytest tests/ -q: 156 passed, 1 known OpenBLAS warning
MusicBrainz/pilot tests: 31 passed (14 client + 17 pilot)
ruff check .: All checks passed!
pip check: No broken requirements found.
notebook: 18/18 code cells executed, 0 errors, 30/30 assertions passed
figures: 11 PNG under artifacts/figures/metadata_pilot/
raw hash: unchanged from Step 2.3 baseline
contact disclosed: false
git diff --check: clean
git branch / HEAD: meng / 6dabf7c
```

The notebook initially failed to resolve a relative report path from the kernel
working directory. Its path discovery was aligned with the Step 2.5 notebook and
it was rebuilt and executed successfully from a fresh kernel. No API data was
refetched during notebook execution.

### Step 2.6 final technical review

Recomputed both reports offline from their original per-item results. The historical collector recorded 426 attempts and at least 467 wire requests. The six exact search matches are advisory candidates. The corrected catalog estimates are 46.12% genre and 49.09% tag coverage. The pilot now validates report and cache paths before accessing raw data. The notebook presents the corrected results and checks them against the JSON. Step 2.6 awaits owner approval before Step 2.7.

### Step 2.6 final verification (2 December 2026)

Completed the remaining evidence corrections without expanding the pilot or
refetching successful cached metadata. The report schema was raised to `1.1.0`
and now reports lookup, genre and tag coverage separately for each popularity
stratum; design-based population estimates for the 961,416-MBID pool; reconciled
logical calls, attempts, retries, redirects, searches and cache hits; and
full-catalog time, storage and alternative-strategy estimates.

The legacy live client auto-followed redirects and throttled only logical
attempts. The corrected client uses manual bounded hops and throttles every wire
request. The live count is therefore disclosed as a lower bound: 426 recorded
attempts plus at least 41 redirect hops gives at least 467 HTTP requests. The
final replay reused 329 successful responses and made one request for the
intentionally uncached `not_found` case, with zero retry wait.

Search status `confirmed` was renamed `high_confidence_candidate` and every
assignment remains advisory with `assigned_track_mbid: null`. Regenerated report:
`2026-12-02T05:14:22.712356Z`, overall `PASS`, 16/16 checks. Rebuilt and executed
the notebook from a fresh kernel for schema `1.1.0`: 39 cells (18 code), 0 errors,
30/30 JSON-agreement assertions and 11 figures. Full validation passed 156 tests,
31 targeted MusicBrainz/pilot tests, Ruff, `pip check` and the environment check.
Step 2.6 remains complete; Step 2.7 and later work are unchanged.

## Step 2.7 · Phase 2 final review · 1 December 2026

The owner approved Step 2.6 and authorized documentation and planning for Step 2.7 only. Consolidated the [final report](phase2_final_report.md), [preprocessing policy](preprocessing_policy.md), [metadata strategy](metadata_strategy.md) and [Phase 3 roadmap](phase3_roadmap.md). Updated the README and inventory. During notebook review, refreshed stale Windows validation output in notebook 00 and corrected the saved kernel selections in 00 and 01. Notebook code was unchanged.

Validation in WSL Python 3.14.4 passed 130 tests, Ruff, pip check, environment validation and Git whitespace checks. All three raw SHA-256 baselines matched. Reviewed four executed notebooks, six JSON reports and protected paths. No new metadata collection or Phase 3 processing took place. Phase 2 is ready for final owner approval; Step 3.1 awaits separate authorization.

## Step 3.1 · Preprocessing foundation · 1 December 2026

The owner approved Phase 2 and the dataset, identity, metadata and evaluation policies, and authorized Step 3.1 only. Preflight passed 130 tests in the WSL Python 3.14.4 environment. The raw README and both TSV files matched all three SHA-256 baselines.

Added the versioned YAML configuration, five schema contracts, a bounded streaming reader, an atomic manifest writer, synthetic fixtures, a benchmark and notebook 04. Two 200,000-row passes agreed on the output digest. The first pass achieved 120,699 rows/s, the replay 272,827 rows/s, and peak process RSS was 196.22 MiB. The [foundation report](preprocessing_foundation.md) documents the storage estimate, limits, test evidence and reproduction command.

Final validation passed 151 tests, Ruff, pip check, the WSL environment checker, notebook agreement and Git whitespace checks. Step 3.2 was subsequently authorized and is now completed and validated (below).

## Step 3.2 · Data cleaning · 2 December 2026

The owner approved Step 3.1 and authorized Step 3.2. Benchmarked 30,000 real rows before the full run. Published validated Parquet for 19,150,865 retained, two quarantined and one redundant event. Cross-chunk duplicate confirmation, unchanged raw values, conflict flags and source-line lineage are covered by the tests and notebook. Full measured processing and readback took 432.7 seconds at 1516.0 MiB peak RSS. All 156 tests and notebook agreement checks passed. See the [cleaning report](data_cleaning_report.md). At that gate Step 3.2 awaited owner approval and Step 3.3 was not authorized; both later advanced (see below).

### Step 3.2 final documentation and approval gate (2 December 2026)

Finalized the written evidence without rerunning full-dataset processing. Confirmed
the exact accounting of 19,150,868 source events into 19,150,865 cleaned, two
quarantined and one redundant record; recomputed the three published Parquet
file hashes against the manifest; rechecked the source and companion raw
fingerprints; and confirmed the 432.7 s, 44,259 rows/s and 1516.0 MiB resource
measurements. Notebook 05 remains executed with `AGREEMENT: PASS`, and the full
suite passes 156 tests with Ruff, `pip check`, the environment checker and Git
whitespace checks clean.

Updated the README, foundation report, cleaning report, Phase 3 roadmap and this
log to one status: Step 3.1 approved; Step 3.2 completed and validated, awaiting
owner approval; Step 3.3 — Song Identity Resolution — not authorized. No raw data
was modified, no full-dataset run was repeated, and no commit or push was made.

## Step 3.3 · Song identity resolution · 2 December 2026

The owner approved Step 3.2 and authorized Step 3.3 only. Preflight passed 163
tests (156 existing plus seven new identity cases), Ruff, `pip check`, the WSL
environment checker, the cleaned Parquet hash and all three raw SHA-256 baselines;
128.43 GiB was free. The full two-pass run keyed all 19,150,865 cleaned events with
zero loss: 16,982,277 in the recording-MBID namespace and 2,168,588 in the
artist–title fallback namespace. The derived catalog holds 961,416 MBID keys and
543,786 fallback keys, kept strictly separate. Approved NFC/trim normalization
explained a small delta from raw-string audits: 14 fewer normalized artist–title
pairs, 2 fewer normalized artist names, one additional normalized conflict group
and nine additional conflict-flagged events. Ambiguity remains preserved and
flagged: 2,295 artist names with multiple artist IDs, 131 artist IDs with multiple
names, 4,518 artist–title pairs with multiple recording MBIDs and 489,021 events
requiring identity review. The run took 393.076 seconds of measured processing at 48,720 events/s
(453.26 seconds full-command wall clock at 42,251 events/s) and 2,492 MiB peak
RSS; the output Parquet is 954,311,795 bytes. Notebook 06 executed
from a fresh kernel with `AGREEMENT: PASS`, and readback proved exact row,
namespace and source-column agreement. See the [identity report](song_identity_report.md).

Step 3.3 was subsequently approved by the owner and Step 3.4 was authorized (see
below). No raw data was modified, no external identity was assigned, no split or
model was built, and no commit or push was made.

## Step 3.4 · Chronological splitting and leakage prevention · 2 December 2026

The owner approved Step 3.3 and authorized Step 3.4 only. Preflight rechecked the
identity Parquet (19,150,865 rows, 954,311,795 bytes, SHA-256
`cbb913783de64a38fba765f9cfab21a8296054a38b1cee52fd8aaa79e1f5d696`), the cleaned
Parquet, all three raw SHA-256 baselines and the 163-test baseline. The approved
`phase2-approved-v1` configuration was used unchanged.

The full run partitioned all 19,150,865 events into one global UTC chronology:
training through `2008-10-16T19:54:43Z` (15,320,692 rows), validation through
`2009-02-02T16:02:03Z` (1,915,087 rows) and test after it (1,915,086 rows).
Achieved shares were 80.000000% / 10.000003% / 9.999997%; the ±1-event deviation
from the 10% target is integer rounding on an odd total. The sorted union of split
source lines equals the identity input exactly, with no duplicate source line and
no timestamp overlap. The first event is `2005-02-14T00:00:07Z`; the last is
`2009-06-19T21:31:16Z`. Each boundary timestamp contained one event; equal-time
behavior is covered by unit tests.

Training-only support of one produced a catalog of 920 users and 1,267,416 items;
all 15,320,692 training events are candidate eligible. Held-out interactions were
classified without deletion: validation has 1,563,976 warm, 63,411 cold-user,
256,964 cold-item and 30,736 both-cold events (84.98% candidate eligible, 15.02%
unreachable); test has 1,307,683, 158,638, 373,233 and 75,532 events respectively
(76.57% candidate eligible, 23.43% unreachable). Across the full data, all 992
users and all 1,505,202 identity items appear; 72 users and 237,786 items never
appear in training.

The run took 513.989 seconds of measured processing at 37,259 events/s (554.12
seconds full-command wall clock at 34,561 events/s) with 2,836.6 MiB peak RSS. The
three Zstandard Parquet files total 1,021,473,520 bytes. Notebook 07 executed from
a fresh kernel with `AGREEMENT: PASS` and four figures; an independent verifier
recomputed file hashes, coverage, chronology, training sets and every cold-start
count. Final validation passed 171 tests (163 existing plus eight new split
cases), Ruff, `pip check`, the environment checker and Git whitespace checks. See
the [splitting report](chronological_splitting_report.md).

Step 3.4 is completed and validated, awaiting owner approval. Step 3.5 —
User–Item Mappings and Sparse Matrices — is not authorized. No previous dataset
was modified, no mapping or sparse matrix was built, no model was trained, and no
commit or push was made.
