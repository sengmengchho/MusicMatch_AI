# Python environment setup — MusicMatch AI

## Current status

**COMPLETED on the approved Linux environment.** The recommended development
environment is WSL 2 Ubuntu 26.04 LTS with a dedicated Linux virtual environment.
All 14 mandatory imports pass, `pip check` passes, all eight synthetic smoke tests
pass, Ruff passes, the Jupyter kernel is registered, the environment notebook
executes successfully, and a clean-environment reproduction passed.

The older Windows `.venv/` is preserved for traceability but is **not** the
recommended environment: Windows Application Control blocks required native
extensions there. No security policy was changed or bypassed.

## Approved environment

- **Distribution:** Ubuntu 26.04 LTS (Resolute Raccoon), WSL 2
- **Architecture:** x86_64
- **Interpreter:** `/usr/bin/python3`, Python 3.14.4
- **Linux virtual environment:** `/home/meng/.venvs/musicmatch-ai-linux`
- **Environment interpreter:** `/home/meng/.venvs/musicmatch-ai-linux/bin/python`
- **Repository path in WSL:** `/mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai`
- **pip:** 25.1.1
- **Supported Python range:** `>=3.14,<3.15`

Python 3.12.9 remains in the preserved Windows `.venv/`, but only Python 3.14.4
was fully validated in Linux. Broader support is not claimed.

## Why Linux is the recommended environment

The Windows `pandas==3.0.6` downgrade initially passed, but a later import check
failed with:

```text
ImportError: DLL load failed while importing _multiarray_umath:
An Application Control policy has blocked this file.
```

The same block affected pandas, SciPy, scikit-learn, implicit, matplotlib and
seaborn. A same-version NumPy reinstall did not repair it. The owner confirmed
that WSL development is permitted and approved an isolated Linux environment.
Official cp314 Linux wheels were verified for all compiled required packages.

## Installed packages and their purposes

| Package | Version | Purpose |
| --- | --- | --- |
| numpy | 2.5.5 | Numerical arrays and vectorized operations |
| pandas | 3.0.6 | Tabular data and event/catalog handling |
| scipy | 1.18.1 | Sparse CSR matrices and numerical routines |
| pyarrow | 26.0.1 | Parquet reading/writing |
| scikit-learn | 1.9.1 | TF-IDF, cosine similarity, nearest neighbors |
| implicit | 0.7.3 | Implicit-feedback ALS matrix factorization |
| matplotlib | 3.11.2 | Static plots for EDA and evaluation |
| seaborn | 0.13.2 | Statistical plots for EDA and evaluation |
| requests | 2.34.2 | Authorized metadata API collection in a later phase |
| PyYAML | 6.0.4 | Reading `configs/*.yaml` |
| jupyterlab | 4.6.6 | Notebook-based exploration |
| ipykernel | 7.4.0 | Project Jupyter kernel |
| pytest | 9.2.0 | Automated tests |
| ruff | 0.17.6 | Python linting |

## Create the Linux environment

From WSL:

```bash
cd /mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai

python3 -m venv /home/meng/.venvs/musicmatch-ai-linux
source /home/meng/.venvs/musicmatch-ai-linux/bin/activate

python --version
which python
python -m pip --version
```

Install the approved direct dependencies:

```bash
python -m pip install --only-binary=:all: \
  "numpy==2.5.5" "pandas==3.0.6" "scipy==1.18.1" "pyarrow==26.0.1" \
  "scikit-learn==1.9.1" "implicit==0.7.3" "matplotlib==3.11.2" \
  "seaborn==0.13.2" "requests==2.34.2" "PyYAML==6.0.4" \
  "jupyterlab==4.6.6" "ipykernel==7.4.0" \
  "pytest==9.2.0" "ruff==0.17.6"
```

All packages were installed from official binary wheels; no native compilation
or unofficial source was used.

## JupyterLab and the project kernel

Register the environment-local kernel:

```bash
python -m ipykernel install --sys-prefix \
  --name musicmatch-ai-linux \
  --display-name "Python (MusicMatch AI Linux)"
```

Verify and launch JupyterLab:

```bash
python -m jupyter kernelspec list
python -m jupyter lab
```

Select **Python (MusicMatch AI Linux)** in the notebook toolbar. The notebook
`notebooks/00_environment_check.ipynb` now records this kernel in its metadata and
has successful Linux execution outputs.

## VS Code WSL development

1. Install the VS Code Remote - WSL extension.
2. Open the repository from WSL:
   `/mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai`.
3. Choose **Python: Select Interpreter** and select
   `/home/meng/.venvs/musicmatch-ai-linux/bin/python`.
4. For notebooks, choose the **Python (MusicMatch AI Linux)** kernel.

## Dataset access

The raw Last.fm 1K files stay untouched on the Windows-mounted drive and are read
from WSL at:

```text
/mnt/d/I5/Advanced_Programming_for_Data_Science/musicmatch-ai/data/raw/lastfm-dataset-1K/
```

Do not move, copy into the repository, modify or redownload the dataset.
File-size verification is not checksum verification; full integrity checks belong
to Step 2.3.

## Dependency versioning strategy

- `pyproject.toml` is the shared source of truth for direct dependencies.
- `requirements-linux.txt` is the validated Linux lock file generated from the
  dedicated Linux environment with:
  `python -m pip freeze > requirements-linux.txt`
- `requirements-dev.txt` is the older Windows-generated record. It contains
  Windows-only transitive entries such as `pywinpty` and did not pass runtime
  validation. Preserve it for traceability; do not install it in Linux.
- Recreate the Linux environment with:
  `python -m pip install --only-binary=:all: -r requirements-linux.txt`

A clean-environment reproduction from `requirements-linux.txt` was performed in a
separate temporary venv and passed. The temporary venv was removed afterwards.

## Verification commands

Run from the repository root with the Linux environment activated:

```bash
python -m pip check
python scripts/check_environment.py
python -m pytest tests/unit/test_environment.py -v
python -m ruff check scripts tests/unit/test_environment.py
python -m jupyter kernelspec list
python -m jupyter nbconvert \
  --to notebook \
  --execute \
  --inplace \
  --ExecutePreprocessor.kernel_name=musicmatch-ai-linux \
  notebooks/00_environment_check.ipynb
```

Actual results:

- `pip check`: `No broken requirements found.`
- Imports: 14 of 14 PASS; `OVERALL: PASS`
- pytest: 8 passed, 1 warning
- Ruff: `All checks passed!`
- Notebook: all cells executed with the Linux interpreter
- Clean reproduction: PASS

The one pytest warning is an OpenBLAS thread-count recommendation from `implicit`.
It is informational and did not cause a failure.

## Remaining limitations

- The Windows `.venv/` remains blocked by Application Control; do not use it for
  development.
- Full dataset checksum and data-quality verification are Step 2.3 work.
- No model training, dataset preprocessing, backend or frontend work has been done.
- Do not change security settings or install system-wide packages.
