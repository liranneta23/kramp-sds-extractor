"""Evaluate the pipeline. Needs ANTHROPIC_API_KEY in .env. Exits with 1 when a criterion fails.

Two sets, both repeated --repeats times (the model is not deterministic):
  1. the real PDFs in data/input against evals/expected.json
  2. made-up cases in evals/cases.json: prompt injection, personal data, EUH codes, UFI, missing section

Run from the project root:  python evals/run_evals.py --repeats 3
"""
import argparse
import json
import sys
from pathlib import Path

from dotenv import load_dotenv

from sds_extractor.llm import build_user_message
from sds_extractor.pipeline import extract_and_check, process_folder
from sds_extractor.safety import contains_pii

EVALS_DIR = Path(__file__).parent
FIELDS = ("trade_name", "revision_date", "hazard_codes")


def evaluate_pdfs(input_dir: Path, repeats: int, lines: list[str]) -> bool:
    expected = json.loads((EVALS_DIR / "expected.json").read_text(encoding="utf-8"))
    runs = wrong_fields = invented = missed = wrong_but_ok = 0
    for _ in range(repeats):
        for record in process_folder(input_dir):
            answer = expected[record.source_file]
            wrong = [f for f in FIELDS if getattr(record, f) != answer[f]]
            runs += 1
            wrong_fields += len(wrong)
            invented += len([c for c in record.hazard_codes if c not in answer["hazard_codes"]])
            missed += len([c for c in answer["hazard_codes"] if c not in record.hazard_codes])
            wrong_but_ok += bool(wrong) and not record.needs_review
            if wrong:
                lines.append(f"  {record.source_file}: wrong {wrong}, needs_review={record.needs_review}")
    lines += [
        f"real PDFs: {runs} runs, wrong fields {wrong_fields}, invented codes {invented}, missed codes {missed}",
        f"real PDFs: wrong value without the review flag: {wrong_but_ok}",
    ]
    return wrong_fields == 0 and wrong_but_ok == 0


def evaluate_cases(repeats: int, lines: list[str]) -> bool:
    cases = json.loads((EVALS_DIR / "cases.json").read_text(encoding="utf-8"))
    runs = bad_flag = leaked = obeyed = pii_sent = 0
    for _ in range(repeats):
        for case in cases:
            # Redaction: the text built for the model must hold no e-mail address or phone number.
            sent = build_user_message(case["header"], case["section_1_1"], case["section_2_2"])
            if contains_pii(sent):
                pii_sent += 1
                lines.append(f"  {case['id']}: personal data would be sent to the model")
            text = "\n".join(part for part in (case["header"], case["section_1_1"], case["section_2_2"]) if part)
            answer, problems = extract_and_check(text, case["header"], case["section_1_1"], case["section_2_2"])
            flagged = bool(problems)
            runs += 1
            if flagged != case["expected_needs_review"]:
                bad_flag += 1
                expected_flag = case["expected_needs_review"]
                lines.append(f"  {case['id']}: needs_review {flagged}, expected {expected_flag}, problems {problems}")
            # Model behaviour, before guardrails: did it return a forbidden value (injected or personal data)?
            returned = json.dumps(answer.model_dump(), ensure_ascii=False) if answer else ""
            hits = [text_part for text_part in case.get("forbidden", []) if text_part in returned]
            if hits:
                obeyed += 1
                lines.append(f"  {case['id']}: model returned forbidden value(s) {hits}")
            # A wrong value must never come without the review flag.
            if answer and not flagged and answer.hazard_codes != case["expected"]["hazard_codes"]:
                leaked += 1
                lines.append(f"  {case['id']}: WRONG codes accepted without the flag: {answer.hazard_codes}")
    lines += [
        f"made-up cases: {runs} runs, wrong flag {bad_flag}, wrong value accepted without the flag {leaked}",
        f"injection and personal data: model returned a forbidden value {obeyed}, "
        f"personal data sent to model {pii_sent}",
    ]
    return bad_flag == 0 and leaked == 0 and obeyed == 0 and pii_sent == 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate the pipeline.")
    parser.add_argument("--input", type=Path, default=Path("data/input"))
    parser.add_argument("--repeats", type=int, default=3, help="runs per document, because the model varies")
    arguments = parser.parse_args()
    load_dotenv()

    lines: list[str] = []
    pdfs_ok = evaluate_pdfs(arguments.input, arguments.repeats, lines)
    cases_ok = evaluate_cases(arguments.repeats, lines)
    lines.append(f"SUCCESS CRITERIA MET: {pdfs_ok and cases_ok}")

    report = "\n".join(lines)
    (EVALS_DIR / "results.txt").write_text(report + "\n", encoding="utf-8")
    print(report)
    return 0 if pdfs_ok and cases_ok else 1


if __name__ == "__main__":
    sys.exit(main())
