"""Print a clear PASS/FAIL report for the MusicMatch AI Python environment.

This script only imports packages. It does not install anything, access the
network, read credentials or touch the Last.fm dataset.
"""

import importlib
import sys

REQUIRED_MODULES = (
    "numpy",
    "pandas",
    "scipy",
    "pyarrow",
    "sklearn",
    "implicit",
    "matplotlib",
    "seaborn",
    "requests",
    "yaml",
    "jupyterlab",
    "ipykernel",
    "pytest",
    "ruff",
)


def version_of(module: object) -> str:
    """Return a printable version string for an imported module."""
    return str(getattr(module, "__version__", "unknown"))


def main() -> int:
    """Run all import checks and return a process exit code."""
    print(f"Python executable: {sys.executable}")
    print(f"Python version: {sys.version.split()[0]}")
    in_venv = sys.prefix != sys.base_prefix
    print(f"Virtual environment: {'YES' if in_venv else 'NO'}")
    print(f"sys.prefix: {sys.prefix}")
    print("Required imports:")

    failures: list[str] = []
    for name in REQUIRED_MODULES:
        try:
            module = importlib.import_module(name)
        except Exception as exc:
            failures.append(name)
            print(f"FAIL {name}: {type(exc).__name__}: {exc}")
        else:
            print(f"PASS {name}: {version_of(module)}")

    print()
    if failures:
        print(f"OVERALL: FAIL ({len(failures)} failed: {', '.join(failures)})")
        return 1
    print("OVERALL: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
