"""Command line entry point: python -m sds_extractor --input data/input --output output"""
import argparse
import logging
import sys
import uuid
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger("sds_extractor")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract fields from Safety Data Sheets with an LLM.")
    parser.add_argument("--input", type=Path, default=Path("data/input"))
    parser.add_argument("--output", type=Path, default=Path("output"))
    parser.add_argument("--logs", type=Path, default=Path("logs"))
    parser.add_argument("--verbose", action="store_true", help="also log the text of sections 1.1 and 2.2")
    return parser.parse_args()


def setup_logging(logs_dir: Path, run_id: str, verbose: bool) -> None:
    """Log to the console and to logs/run_<timestamp>.log."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = logs_dir / f"run_{datetime.now():%Y%m%d_%H%M%S}.log"
    formatter = logging.Formatter(f"%(asctime)s %(levelname)s [{run_id}] %(message)s")
    for handler in (logging.StreamHandler(), logging.FileHandler(log_file, encoding="utf-8")):
        handler.setFormatter(formatter)
        logger.addHandler(handler)
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)


def main() -> int:
    load_dotenv()  # reads ANTHROPIC_API_KEY from .env
    arguments = parse_arguments()
    setup_logging(arguments.logs, uuid.uuid4().hex[:8], arguments.verbose)

    if not arguments.input.is_dir():
        logger.error("input folder not found: %s", arguments.input)
        return 1
    pdf_count = sum(1 for p in arguments.input.iterdir() if p.is_file() and p.suffix.lower() == ".pdf")
    logger.info("found %d PDF files in %s (extraction is added in the next steps)", pdf_count, arguments.input)
    return 0


if __name__ == "__main__":
    sys.exit(main())
