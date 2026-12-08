"""Shared base utilities, exceptions, and Gemini client wrapper for HireFlow AI agents."""

from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any, Optional, Type, TypeVar

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

load_dotenv()

logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
FALLBACK_GEMINI_MODELS = {
    "gemini-3.5-flash-lite": "gemini-3.5-flash",
}
TRANSIENT_API_STATUS_CODES = {429, 500, 502, 503, 504}
DEFAULT_RETRY_DELAYS = (1.0, 2.0)

ModelT = TypeVar("ModelT", bound=BaseModel)


class HireFlowAgentError(Exception):
    """Base exception for errors raised by HireFlow AI agents."""


class ConfigurationError(HireFlowAgentError):
    """Raised when required configuration such as GEMINI_API_KEY is missing."""


class InvalidInputError(HireFlowAgentError):
    """Raised when provided input text or uploaded document is invalid or empty."""


class AIServiceError(HireFlowAgentError):
    """Raised when the upstream Gemini API request fails."""


class MalformedResponseError(HireFlowAgentError):
    """Raised when the Gemini API returns empty or malformed structured output."""


def normalize_string_field(value: Any) -> str:
    """Convert None to empty string and strip surrounding whitespace."""
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("Expected a string or null value.")
    return value.strip()


def normalize_string_list(value: Any) -> list[str]:
    """Convert None to empty list and strip empty entries from string lists."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError("Expected a list of strings or null value.")

    cleaned: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise ValueError("All list items must be strings.")
        stripped = item.strip()
        if stripped:
            cleaned.append(stripped)
    return cleaned


def strip_markdown_fences(raw_text: str) -> str:
    """Remove optional markdown code block fences around JSON text."""
    text = raw_text.strip()
    fence_match = re.match(
        r"^```(?:json)?\s*\n?(.*?)\n?```$",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if fence_match:
        return fence_match.group(1).strip()
    return text


def format_text_or_model_input(value: Any, field_name: str) -> str:
    """Validate and serialize a raw string, dict, or Pydantic model for prompting."""
    if isinstance(value, BaseModel):
        return value.model_dump_json(indent=2)
    if isinstance(value, dict):
        if not value:
            raise InvalidInputError(f"{field_name} object must not be empty.")
        return json.dumps(value, indent=2, ensure_ascii=False)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise InvalidInputError(f"{field_name} must not be empty.")
        return stripped
    raise InvalidInputError(f"{field_name} must be a non-empty string or JSON object.")


class BaseGeminiAgent:
    """Base class for HireFlow AI agents backed by the official Google Gemini SDK."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        client: Optional[genai.Client] = None,
        retry_delays: tuple[float, ...] = DEFAULT_RETRY_DELAYS,
    ) -> None:
        """Initialize the agent with optional API key, model name, or injected client."""
        self._api_key = (
            api_key.strip() if isinstance(api_key, str) else os.getenv("GEMINI_API_KEY", "").strip()
        )
        env_model = os.getenv("GEMINI_MODEL", "").strip()
        self.model = (
            model.strip()
            if isinstance(model, str) and model.strip()
            else (env_model or DEFAULT_GEMINI_MODEL)
        )
        self._client = client
        self.retry_delays = retry_delays

    def _get_client(self) -> genai.Client:
        """Return an initialized Gemini client or raise ConfigurationError if unconfigured."""
        if self._client is not None:
            return self._client

        api_key = self._api_key or os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise ConfigurationError(
                "GEMINI_API_KEY is not configured. Set it in your .env file or environment."
            )

        self._client = genai.Client(api_key=api_key)
        return self._client

    def _generate_structured(
        self,
        *,
        system_instruction: str,
        prompt: str,
        response_schema: Type[ModelT],
        temperature: float = 0.1,
    ) -> ModelT:
        """Send a prompt to Gemini and validate JSON output against a Pydantic model."""
        client = self._get_client()
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
            response_mime_type="application/json",
            response_schema=response_schema,
        )

        max_attempts = 1 + len(self.retry_delays)
        response: Any = None
        active_model = self.model
        fallback_used = False

        for attempt in range(max_attempts + 1):
            try:
                response = client.models.generate_content(
                    model=active_model,
                    contents=prompt,
                    config=config,
                )
                break
            except genai_errors.APIError as exc:
                code = getattr(exc, "code", None)
                is_transient = code in TRANSIENT_API_STATUS_CODES
                if is_transient and attempt < len(self.retry_delays):
                    delay = self.retry_delays[attempt]
                    logger.warning(
                        "Transient Gemini API error in %s (model=%s, code=%s); retrying in %.1fs (attempt %d/%d).",
                        type(self).__name__,
                        active_model,
                        code,
                        delay,
                        attempt + 1,
                        max_attempts,
                    )
                    if delay > 0:
                        time.sleep(delay)
                    continue

                if is_transient and not fallback_used:
                    fallback_model = FALLBACK_GEMINI_MODELS.get(active_model)
                    if fallback_model:
                        fallback_used = True
                        active_model = fallback_model
                        logger.warning(
                            "Switching %s to fallback model %s after transient HTTP %s.",
                            type(self).__name__,
                            active_model,
                            code,
                        )
                        continue

                logger.error(
                    "Gemini API error during %s (model=%s, code=%s).",
                    type(self).__name__,
                    active_model,
                    code if code is not None else "unknown",
                )
                if is_transient:
                    raise AIServiceError(
                        f"Upstream Gemini AI service is temporarily unavailable (HTTP {code}). Please retry shortly."
                    ) from exc
                raise AIServiceError("Upstream Gemini API request failed.") from exc
            except Exception as exc:
                logger.error(
                    "Unexpected error in %s while calling Gemini API: %s",
                    type(self).__name__,
                    type(exc).__name__,
                )
                raise AIServiceError("Failed to communicate with the Gemini AI service.") from exc

        return self._parse_response(response, response_schema)

    def _parse_response(self, response: Any, response_schema: Type[ModelT]) -> ModelT:
        """Parse and validate the raw Gemini SDK response into the target Pydantic schema."""
        raw_text = getattr(response, "text", None)
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise MalformedResponseError("Gemini returned an empty response.")

        cleaned_text = strip_markdown_fences(raw_text)

        try:
            payload = json.loads(cleaned_text)
        except json.JSONDecodeError as exc:
            logger.warning("Failed to decode JSON from Gemini response in %s.", type(self).__name__)
            raise MalformedResponseError("Gemini returned invalid JSON.") from exc

        if not isinstance(payload, dict):
            raise MalformedResponseError("Gemini response JSON must be an object.")

        try:
            return response_schema.model_validate(payload)
        except ValidationError as exc:
            logger.warning(
                "Gemini JSON failed %s schema validation.",
                response_schema.__name__,
            )
            raise MalformedResponseError("Gemini response did not match the expected schema.") from exc
