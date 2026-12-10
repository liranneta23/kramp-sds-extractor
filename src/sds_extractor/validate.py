"""Guardrails on the model's answer. Each function returns a list of problems; empty means fine.

The model proposes values. These plain checks decide whether a value can be trusted.
Every value must be written in the document, next to its label, which also limits what a prompt injection can do.
"""
import re
from datetime import date, datetime, timedelta

from sds_extractor import config, safety

# "20.04.2026", "21-7-2026", "5/3/2025": day, month, four-digit year.
DATE_PATTERN = re.compile(r"(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{4})")

# A revision date has a revision label right before it ("herzien op: 20.04.2026", "Datum herziening: 21-7-2026")
# or in brackets right after it ("21-7-2026 (Datum herziening)"). A print or issue date next to it has neither,
# even when they sit on the same line: "Afdrukdatum: 08.07.2026 ... herzien op: 20.04.2026".
REVISION_LABELS = r"herzien|herziening|revisie|revision"
LABEL_BEFORE_PATTERN = re.compile(rf"(?:{REVISION_LABELS})\D{{0,15}}$", re.IGNORECASE)
LABEL_AFTER_PATTERN = re.compile(rf"^\s*\([^)]{{0,20}}(?:{REVISION_LABELS})", re.IGNORECASE)

# The trade name follows one of these labels on its line in section 1.1: "Handelsnaam : Kroon-Oil Fuel Optimix 2T".
TRADE_NAME_LABEL_PATTERN = re.compile(r"handelsnaam|productnaam|trade name|product name", re.IGNORECASE)

# "UFI" label, or the code itself: "F880-50PP-P00D-6M85" (four blocks of four characters).
UFI_PATTERN = re.compile(r"\bUFI\b|\b[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}\b")

# "H225", also inside "H225Licht" or "H361f". Not "EUH066" (the H follows a letter) and not "P210".
# EUH codes are excluded by decision, see the README.
HAZARD_CODE_PATTERN = re.compile(r"(?<![A-Za-z0-9])H\d{3}(?!\d)")


def validate_answer(answer, text: str, section_1_1: str | None, section_2_2: str | None) -> list[str]:
    """All guardrails for the three fields. `answer` has trade_name, revision_date and hazard_codes."""
    return (
        validate_trade_name(answer.trade_name, section_1_1)
        + validate_revision_date(answer.revision_date, text)
        + validate_hazard_codes(answer.hazard_codes, section_2_2)
    )


def validate_trade_name(name: str | None, section_1_1: str | None) -> list[str]:
    if section_1_1 is None:
        return ["section 1.1 not found"]
    if not name:
        return ["trade name not found"]
    problems = []
    if name not in section_1_1:
        problems.append("trade name does not appear in section 1.1")
    elif not is_after_trade_name_label(name, section_1_1):
        problems.append("trade name does not follow a trade name label in section 1.1")
    if "\n" in name:
        problems.append("trade name is not a single line")
    if UFI_PATTERN.search(name):
        problems.append("trade name contains a UFI")
    if safety.contains_pii(name):
        problems.append("trade name contains personal data")
    return problems


def is_after_trade_name_label(name: str, section_1_1: str) -> bool:
    """True if some line of section 1.1 has a trade name label before the name."""
    return any(
        name in line and TRADE_NAME_LABEL_PATTERN.search(line[: line.index(name)])
        for line in section_1_1.splitlines()
    )


def validate_revision_date(value: str | None, document_text: str, today: date | None = None) -> list[str]:
    """The date must be a real dd/mm/yyyy date, not in the future, not too old, and written next to a revision label."""
    if not value:
        return ["revision date not found"]
    try:
        parsed = datetime.strptime(value, "%d/%m/%Y").date()
    except ValueError:
        return [f"revision date '{value}' is not a real dd/mm/yyyy date"]
    today = today or date.today()
    if parsed > today:
        return [f"revision date {value} is in the future"]
    if parsed < today - timedelta(days=365 * config.MAX_REVISION_AGE_YEARS):
        return [f"revision date {value} is more than {config.MAX_REVISION_AGE_YEARS} years old"]
    written, labelled = set(), set()
    for line in document_text.splitlines():
        for match in DATE_PATTERN.finditer(line):
            day, month, year = (int(part) for part in match.groups())
            written.add((day, month, year))
            if LABEL_BEFORE_PATTERN.search(line[: match.start()]) or LABEL_AFTER_PATTERN.search(line[match.end() :]):
                labelled.add((day, month, year))
    key = (parsed.day, parsed.month, parsed.year)
    if key not in written:
        return [f"revision date {value} is not written anywhere in the document"]
    if key not in labelled:
        return [f"revision date {value} is not next to a revision label (it may be a print or issue date)"]
    return []


def validate_hazard_codes(codes: list[str], section_2_2: str | None) -> list[str]:
    """Every code must be written in section 2.2, and every code written there must be returned.

    Section 2.2 missing is a failure. Section 2.2 found with no codes is a valid result.
    """
    if section_2_2 is None:
        return ["section 2.2 not found"]
    written = list(dict.fromkeys(HAZARD_CODE_PATTERN.findall(section_2_2)))
    problems = []
    if len(codes) != len(set(codes)):
        problems.append("hazard codes are not unique")
    for code in codes:
        if code not in written:
            problems.append(f"{code} does not appear in section 2.2")
    missed = [code for code in written if code not in codes]
    if missed:
        problems.append(f"codes written in section 2.2 but not returned: {missed}")
    return problems
