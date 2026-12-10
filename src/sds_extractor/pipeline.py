"""Run the steps for each PDF. One broken file must not stop the batch."""
import json
import logging
from pathlib import Path

from sds_extractor.schema import ExtractionRecord

logger = logging.getLogger(__name__)


def write_results(records: list[ExtractionRecord], output_dir: Path) -> None:
    """results.json has every record. needs_review.json has only the records a person must check."""
    output_dir.mkdir(parents=True, exist_ok=True)
    for file_name, selected in (
        ("results.json", records),
        ("needs_review.json", [record for record in records if record.needs_review]),
    ):
        content = json.dumps([record.model_dump() for record in selected], indent=2, ensure_ascii=False)
        (output_dir / file_name).write_text(content, encoding="utf-8")
    logger.info("wrote results.json and needs_review.json to %s", output_dir)
