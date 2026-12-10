"""Read a PDF into the text a person can see: text hidden under a white box is left out."""
import logging
from pathlib import Path

import pdfplumber
from pdfminer.layout import LTChar, LTCurve, LTFigure, LTRect

logger = logging.getLogger(__name__)


def read_pdf(pdf_path: Path) -> list[str]:
    """Visible text, one string per page."""
    pages: list[str] = []
    hidden_count = 0
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            hidden_chars = find_hidden_chars(page)
            hidden_count += len(hidden_chars)
            pages.append(remove_chars(page, hidden_chars).extract_text() or "")
    if hidden_count:
        logger.info("%s: ignored %d characters hidden under white boxes", pdf_path.name, hidden_count)
    return pages


def find_hidden_chars(page: pdfplumber.page.Page) -> list[LTChar]:
    """Characters that a white filled rectangle, drawn later, paints over.

    Some PDFs hide an old text under a white box and draw the new text on top.
    Only the paint order tells the two apart: text drawn after the box stays visible.
    """
    drawn: list[LTChar] = []
    hidden: list[LTChar] = []
    for item in paint_order(page.layout):
        if isinstance(item, LTChar):
            drawn.append(item)
        elif is_white_box(item):
            covered = [char for char in drawn if is_inside(char, item)]
            hidden.extend(covered)
            drawn = [char for char in drawn if char not in covered]
    return hidden


def paint_order(container):
    """Drawn objects of a page in the order the PDF paints them."""
    for item in container:
        if isinstance(item, LTFigure):
            yield from paint_order(item)
        else:
            yield item


def is_white_box(item) -> bool:
    big_enough = item.width >= 1 and item.height >= 1
    return isinstance(item, (LTRect, LTCurve)) and item.fill and big_enough and is_white(item.non_stroking_color)


def is_white(color) -> bool:
    """White in gray, RGB or CMYK: (1,), (1, 1, 1) or (0, 0, 0, 0)."""
    if isinstance(color, (int, float)):
        color = (color,)
    if not color:
        return False
    if len(color) == 4:  # CMYK: white means no ink
        return all(value <= 0.01 for value in color)
    return all(value >= 0.99 for value in color)


def is_inside(char: LTChar, box) -> bool:
    center_x, center_y = (char.x0 + char.x1) / 2, (char.y0 + char.y1) / 2
    return box.x0 <= center_x <= box.x1 and box.y0 <= center_y <= box.y1


def remove_chars(page: pdfplumber.page.Page, hidden_chars: list[LTChar]):
    """The page without the hidden characters, so text extraction ignores them."""
    if not hidden_chars:
        return page
    hidden_keys = {(round(c.x0, 2), round(page.height - c.y1, 2), c.get_text()) for c in hidden_chars}

    def keep(obj: dict) -> bool:
        if obj["object_type"] != "char":
            return True
        return (round(obj["x0"], 2), round(obj["top"], 2), obj["text"]) not in hidden_keys

    return page.filter(keep)
