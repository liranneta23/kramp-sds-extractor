"""All model calls live here, behind one plain function.

Another provider (for example Gemini on Google Cloud) could replace extract_with_llm
without touching the rest of the pipeline.
"""
import logging
import os
import time

import anthropic
from anthropic.types import ToolParam
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from sds_extractor import config
from sds_extractor.safety import redact_pii

logger = logging.getLogger(__name__)

TOOL_NAME = "record_fields"


class LlmFields(BaseModel):
    """The structured answer we force the model to give. Its JSON schema is sent to the API."""

    model_config = ConfigDict(extra="forbid")  # an unexpected field makes the answer invalid

    trade_name: str | None = None
    revision_date: str | None = Field(default=None, max_length=10)  # dd/mm/yyyy
    hazard_codes: list[str] = Field(default_factory=list, max_length=50)


def extract_with_llm(header: str, section_1_1: str | None, section_2_2: str | None) -> LlmFields | None:
    """Ask the model for the three fields. None if it is unavailable or never answers validly."""
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        logger.warning("ANTHROPIC_API_KEY is not set; model call skipped")
        return None

    client = anthropic.Anthropic(
        api_key=api_key, timeout=config.LLM_TIMEOUT_SECONDS, max_retries=config.LLM_MAX_RETRIES
    )
    tool: ToolParam = {
        "name": TOOL_NAME,
        "description": "Record the extracted fields.",
        "input_schema": LlmFields.model_json_schema(),
    }
    user_message = build_user_message(header, section_1_1, section_2_2)

    for attempt in range(1, config.LLM_ATTEMPTS + 1):  # one extra attempt when the answer is invalid
        started = time.perf_counter()
        try:
            response = client.messages.create(
                model=config.LLM_MODEL,
                max_tokens=config.LLM_MAX_TOKENS,
                system=config.PROMPT_PATH.read_text(encoding="utf-8"),
                tools=[tool],
                tool_choice={"type": "tool", "name": TOOL_NAME},
                messages=[{"role": "user", "content": user_message}],
            )
        except anthropic.APIError as error:  # timeout, connection problem or error status, after SDK retries
            logger.error("model call failed (attempt %d): %s: %s", attempt, type(error).__name__, error)
            return None

        logger.info(
            "model call: model=%s prompt=%s attempt=%d latency=%.2fs input_tokens=%d output_tokens=%d",
            config.LLM_MODEL, config.PROMPT_VERSION, attempt, time.perf_counter() - started,
            response.usage.input_tokens, response.usage.output_tokens,
        )
        fields = parse_tool_answer(response)
        if fields is not None:
            return fields
    return None


def build_user_message(header: str, section_1_1: str | None, section_2_2: str | None) -> str:
    """The text the model receives. Only the header and the two sections, never the whole document,
    and e-mail addresses and phone numbers are replaced first."""
    missing = "(section not found in the document)"
    return (
        f"<header>\n{redact_pii(header)}\n</header>\n\n"
        f"<section_1_1>\n{redact_pii(section_1_1 or missing)}\n</section_1_1>\n\n"
        f"<section_2_2>\n{redact_pii(section_2_2 or missing)}\n</section_2_2>"
    )


def parse_tool_answer(response) -> LlmFields | None:
    """The tool call from the response. None if it is missing or does not fit the schema."""
    for block in response.content:
        if block.type == "tool_use" and block.name == TOOL_NAME:
            try:
                return LlmFields.model_validate(block.input)
            except ValidationError as error:
                logger.warning("model answer does not fit the schema: %s", error)
    return None
