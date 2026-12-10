"""Run the steps for each PDF. One broken file must not stop the batch."""
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from pathlib import Path

from sds_extractor import config, llm, safety, validate
from sds_extractor.pdf_reader import read_pdf
from sds_extractor.schema import ExtractionRecord
from sds_extractor.sections import find_header, find_section

logger = logging.getLogger(__name__)

# The file being processed in this thread. The log format shows it on every line, also for model calls.
current_file: ContextVar[str] = ContextVar("current_file", default="run")


def extract_and_check(
    text: str, header: str, section_1_1: str | None, section_2_2: str | None
) -> tuple[llm.LlmFields | None, list[str]]:
    """Model call plus every guardrail. Used for each PDF and by the evaluation.

    Returns the model's answer (None if there is none) and the list of problems.
    """
    sent_to_model = "\n".join(part for part in (header, section_1_1, section_2_2) if part)
    if len(sent_to_model) > config.MAX_MODEL_INPUT_CHARS:
        return None, [f"input too long for the model ({len(sent_to_model)} characters)"]

    injections = safety.find_injection(sent_to_model)
    answer = llm.extract_with_llm(header, section_1_1, section_2_2)
    if answer is None:
        return None, ["model gave no usable answer (unavailable or invalid)"]

    problems = validate.validate_answer(answer, text, section_1_1, section_2_2)
    problems += [f"possible prompt injection in the document: '{snippet}'" for snippet in injections]
    return answer, problems


def process_file(pdf_path: Path) -> ExtractionRecord:
    """Read the PDF, ask the model for the three fields, and check them with guardrails."""
    started = time.perf_counter()
    pages = read_pdf(pdf_path)
    text = "\n".join(pages)
    header = find_header(pages[0]) if pages else ""
    section_1_1 = find_section(text, *config.SECTION_TRADE_NAME)
    section_2_2 = find_section(text, *config.SECTION_LABEL_ELEMENTS)
    logger.info("read %d pages", len(pages))
    # Debug logs get the same redacted text the model gets.
    logger.debug("section 1.1:\n%s", safety.redact_pii(section_1_1 or "(not found)"))
    logger.debug("section 2.2:\n%s", safety.redact_pii(section_2_2 or "(not found)"))

    answer, problems = extract_and_check(text, header, section_1_1, section_2_2)
    if answer is None:
        return failed_record(pdf_path, problems[0])

    notes = []
    if section_2_2 is not None and not answer.hazard_codes:
        notes.append("section 2.2 found and contains no H codes")  # a note, not a problem

    needs_review = bool(problems)  # a missing section 2.2 is already one of the problems
    for problem in problems:
        logger.warning("%s", problem)
    logger.info("needs_review=%s in %.2f s", needs_review, time.perf_counter() - started)

    return ExtractionRecord(
        source_file=pdf_path.name,
        trade_name=answer.trade_name,
        revision_date=answer.revision_date,
        hazard_codes=answer.hazard_codes,
        needs_review=needs_review,
        warnings=notes + problems,
        model=config.LLM_MODEL,
        prompt_version=config.PROMPT_VERSION,
        pipeline_version=config.PIPELINE_VERSION,
    )


def failed_record(pdf_path: Path, reason: str) -> ExtractionRecord:
    logger.error("failed: %s", reason)
    return ExtractionRecord(
        source_file=pdf_path.name,
        needs_review=True,
        warnings=[reason],
        pipeline_version=config.PIPELINE_VERSION,
    )


def process_safely(pdf_path: Path) -> ExtractionRecord:
    """process_file, but a file that raises becomes a flagged record, so it cannot stop the batch."""
    current_file.set(pdf_path.name)
    try:
        return process_file(pdf_path)
    except Exception as error:  # noqa: BLE001 - a bad PDF must not stop the batch
        logger.exception("unexpected error")
        return failed_record(pdf_path, f"could not process file: {type(error).__name__}: {error}")


def process_folder(input_dir: Path) -> list[ExtractionRecord]:
    """Process every PDF in a folder, several at a time. Records keep the order of the sorted file names."""
    # The extension is compared in lower case so "X.PDF" is found on Linux too.
    pdf_paths = sorted(p for p in input_dir.iterdir() if p.is_file() and p.suffix.lower() == ".pdf")
    # Files are independent and most of the time goes to waiting for the model, so threads are enough.
    with ThreadPoolExecutor(max_workers=config.MAX_WORKERS) as pool:
        return list(pool.map(process_safely, pdf_paths))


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
