"""Cut a section (for example 2.2) out of the document text."""
import re

# "2.2. Etiketteringselementen" or "<bullet> 2.2 Etiketteringselementen". Not a bare number like "63.0".
HEADING_PATTERN = re.compile(r"^\W{0,3}[ \t]*(\d{1,2}\.\d{1,2})\.?[ \t]+\S", re.MULTILINE)

# "RUBRIEK 1: Identificatie van de stof..." opens section 1. Everything on page 1 before it is the header.
# The documents are Dutch, so the marker is the Dutch word. "RUBRIEK 10" does not count.
HEADER_END_PATTERN = re.compile(r"^\W{0,3}[ \t]*RUBRIEK\s*1\b", re.IGNORECASE | re.MULTILINE)
HEADER_FALLBACK_LINES = 15  # used when page 1 has no such marker


def find_header(first_page: str) -> str:
    """The text of page 1 before the section 1 heading, or its first lines if there is no such heading."""
    match = HEADER_END_PATTERN.search(first_page)
    if match and match.start() > 0:
        return first_page[: match.start()].strip()
    return "\n".join(first_page.splitlines()[:HEADER_FALLBACK_LINES])


def find_section(text: str, start_number: str, end_number: str) -> str | None:
    """Text from the first heading `start_number` up to the heading `end_number`. None if no start heading."""
    headings = list(HEADING_PATTERN.finditer(text))
    starts = [i for i, heading in enumerate(headings) if heading.group(1) == start_number]
    if not starts:
        return None  # only the first occurrence counts: later pages can repeat a heading in a change log

    later = headings[starts[0] + 1 :]
    end_heading = next((heading for heading in later if heading.group(1) == end_number), None)
    if end_heading is None and later:
        end_heading = later[0]  # end heading missing: stop at the next heading of any number
    end_position = end_heading.start() if end_heading else len(text)
    return text[headings[starts[0]].start() : end_position].strip()
