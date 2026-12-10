"""Read a PDF into text, one string per page."""
from pathlib import Path

import pdfplumber


def read_pdf(pdf_path: Path) -> list[str]:
    """The text of each page."""
    with pdfplumber.open(pdf_path) as pdf:
        return [page.extract_text() or "" for page in pdf.pages]
