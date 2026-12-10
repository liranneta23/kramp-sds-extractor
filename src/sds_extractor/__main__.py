"""Command line entry point: python -m sds_extractor --input data/input --output output"""
import argparse
import logging
import os
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

from sds_extractor import config
from sds_extractor.pipeline import current_file, process_folder, write_results

logger = logging.getLogger("sds_extractor")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract fields from Safety Data Sheets with an LLM.")
    parser.add_argument("--input", type=Path, default=Path("data/input"))
    parser.add_argument("--output", type=Path, default=Path("output"))
    parser.add_argument("--logs", type=Path, default=Path("logs"))
    parser.add_argument("--verbose", action="store_true", help="also log the text of sections 1.1 and 2.2")
    return parser.parse_args()


class FileFilter(logging.Filter):
    """Adds the name of the file this thread is processing to every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.source = current_file.get()
        return True


def setup_logging(logs_dir: Path, run_id: str, verbose: bool) -> None:
    """Log to the console and to logs/run_<timestamp>.log."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / f"run_{datetime.now():%Y%m%d_%H%M%S}.log"
    formatter = logging.Formatter(f"%(asctime)s %(levelname)s [{run_id}] [%(source)s] %(message)s")
    for handler in (logging.StreamHandler(), logging.FileHandler(log_file, encoding="utf-8")):
        handler.setFormatter(formatter)
        handler.addFilter(FileFilter())
        logger.addHandler(handler)
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)


def log_model_settings() -> None:
    logger.info(
        "model=%s prompt=%s max_tokens=%s timeout=%ss attempts=%s (temperature and seed not set)",
        config.LLM_MODEL, config.PROMPT_VERSION, config.LLM_MAX_TOKENS, config.LLM_TIMEOUT_SECONDS, config.LLM_ATTEMPTS,
    )


def main() -> int:
    load_dotenv()  # reads ANTHROPIC_API_KEY from .env
    arguments = parse_arguments()
    setup_logging(arguments.logs, uuid.uuid4().hex[:8], arguments.verbose)
    log_model_settings()

    if not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        logger.error("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and add your key.")
        return 1
    if not arguments.input.is_dir():
        logger.error("input folder not found: %s", arguments.input)
        return 1

    started = time.perf_counter()
    records = process_folder(arguments.input)
    write_results(records, arguments.output)
    flagged = sum(r.needs_review for r in records)
    logger.info("summary: %d files, %d need review, %.1f s", len(records), flagged, time.perf_counter() - started)
    return 0


if __name__ == "__main__":
    sys.exit(main())
