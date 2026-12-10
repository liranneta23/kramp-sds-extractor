"""The output record: one per PDF."""
from pydantic import BaseModel, Field


class ExtractionRecord(BaseModel):
    source_file: str
    trade_name: str | None = None
    revision_date: str | None = None  # dd/mm/yyyy
    hazard_codes: list[str] = Field(default_factory=list)
    needs_review: bool = True  # True when a person must check this record; the reasons are in warnings
    warnings: list[str] = Field(default_factory=list)
    model: str = ""  # the model that produced the values
    prompt_version: str = ""  # the prompt file it was given
    pipeline_version: str
