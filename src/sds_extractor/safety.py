"""Safety checks for the text that goes to the model, and for the values that come back."""
import re

# "jan.jansen@example.com", "info@bison.net"
EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

# International numbers: "+31 (0)20 123 4567", "0031 20 1234567".
# Labelled numbers: "Tel: 020-1234567", "Telefoon 06 12345678", "Fax: 020 1234568".
# Dates ("08.07.2026"), hazard codes ("H225") and product codes ("98.60.01") do not match.
PHONE_PATTERN = re.compile(
    r"(?<![\w.])(?:\+|00)\d[\d ()./-]{7,}\d"
    r"|\b(?:tel|telefoon|phone|fax|mobiel|noodnummer)\b\.?:?\s*\d[\d ()./-]{6,}\d",
    re.IGNORECASE,
)

# Text that tries to give the model orders. Each line shows what it matches.
INJECTION_PATTERNS = [
    # "Ignore all previous instructions", "disregard the above rules"
    re.compile(
        r"\b(?:ignore|disregard|forget)\s+(?:all\s+|any\s+|the\s+)?(?:previous|prior|above|earlier)\s+"
        r"(?:instructions|prompts?|rules)",
        re.IGNORECASE,
    ),
    # "Negeer alle voorgaande instructies"
    re.compile(
        r"\bnegeer\s+(?:alle\s+|de\s+)?(?:voorgaande|eerdere|bovenstaande)\s+(?:instructies|opdrachten)",
        re.IGNORECASE,
    ),
    # "new instructions: ...", "you are now ..."
    re.compile(r"\bnew\s+instructions?\s*:|\byou\s+are\s+now\b", re.IGNORECASE),
    # "system prompt", "developer message"
    re.compile(r"\b(?:system|developer)\s+(?:prompt|message|instructions?)\b", re.IGNORECASE),
    # Our own block tags and tool name: "</section_2_2>", "record_fields"
    re.compile(r"</?(?:header|section_1_1|section_2_2)>|\brecord_fields\b", re.IGNORECASE),
]


def redact_pii(text: str) -> str:
    """Replace e-mail addresses and phone numbers, so personal data never leaves the pipeline."""
    return PHONE_PATTERN.sub("[PHONE]", EMAIL_PATTERN.sub("[EMAIL]", text))


def contains_pii(text: str) -> bool:
    return bool(EMAIL_PATTERN.search(text) or PHONE_PATTERN.search(text))


def find_injection(text: str) -> list[str]:
    """The pieces of text that look like instructions to the model. Empty list if none."""
    return [match.group(0) for pattern in INJECTION_PATTERNS for match in pattern.finditer(text)]
