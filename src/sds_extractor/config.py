"""Settings in one place."""
from pathlib import Path

PIPELINE_VERSION = "0.7.0"

# Limit for the dates we accept.
MAX_REVISION_AGE_YEARS = 5  # SDS documents are revised regularly; an older date is often a wrong pick

# Model settings. For this model the SDK (anthropic 2.18.0) rejects a temperature argument and
# the API has no seed or context-window setting. A forced tool call, a schema with size limits,
# a small output limit and only three short text blocks keep the runs focused and cheap.
LLM_MODEL = "claude-haiku-5-5"
LLM_MAX_TOKENS = 500
LLM_TIMEOUT_SECONDS = 30
LLM_MAX_RETRIES = 2  # the SDK retries rate limits and server errors with backoff
LLM_ATTEMPTS = 2  # the first call plus one retry when the answer is invalid

PROMPT_VERSION = "extract_v1"
PROMPT_PATH = Path(__file__).resolve().parents[2] / "prompts" / f"{PROMPT_VERSION}.txt"
