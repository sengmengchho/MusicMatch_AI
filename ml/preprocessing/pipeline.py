"""Run the synthetic Step 3.1 benchmark and publish its execution manifest."""

import argparse
import hashlib
import logging
from datetime import UTC, datetime
from pathlib import Path

from ml.preprocessing.benchmark import benchmark
from ml.preprocessing.config import load_config
from ml.preprocessing.io import publish, report_path

ROOT = Path(__file__).resolve().parents[2]


def run(config_path: Path, root: Path = ROOT) -> dict:
    config = load_config(config_path, root)
    report_path(config)
    logging.info("Starting bounded synthetic benchmark")
    report = benchmark(config)
    report["completed_at_utc"] = datetime.now(UTC).isoformat()
    report["implementation_sha256"] = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path(__file__).parent.glob("*.py"))
    }
    publish(config, report)
    logging.info("Published manifest for %d synthetic rows", report["first_pass"]["rows"])
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "configs/preprocessing.yaml")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    run(parser.parse_args().config)
