"""Command line entry point: python -m sds_extractor (reads data/input, writes output/ and logs/)"""
import logging
import os
import sys
import time
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from sds_extractor import config
from sds_extractor.pipeline import process_folder, write_results

logger = logging.getLogger("sds_extractor")


def setup_logging(logs_dir: Path) -> None:
    """Log to the console and to logs/run_<timestamp>.log."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / f"run_{datetime.now():%Y%m%d_%H%M%S}.log"
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    for handler in (logging.StreamHandler(), logging.FileHandler(log_file, encoding="utf-8")):
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def main() -> int:
    load_dotenv()  # reads ANTHROPIC_API_KEY from .env
    setup_logging(config.LOGS_DIR)

    if not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        logger.error("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key.")
        return 1
    if not config.INPUT_DIR.is_dir():
        logger.error("input folder not found: %s", config.INPUT_DIR)
        return 1

    started = time.perf_counter()
    records = process_folder(config.INPUT_DIR)
    write_results(records, config.OUTPUT_DIR)
    flagged = sum(r.needs_review for r in records)
    logger.info("summary: %d files, %d need review, %.1f s", len(records), flagged, time.perf_counter() - started)
    return 0


if __name__ == "__main__":
    sys.exit(main())
