"""One small wrapper around the Claude API, shared by every AI feature.

Every feature asks for a Pydantic model back (structured outputs), so callers never parse
free text. When no credentials are configured, `ai_available()` is False and the features
skip themselves instead of failing the run.
"""

from __future__ import annotations

import base64
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

import anthropic
from pydantic import BaseModel

from framework.config import get_settings

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AIUnavailableError(RuntimeError):
    """Raised when an AI feature is used but no credentials or opt-in are present."""


def ai_available() -> bool:
    """True when AI is switched on and some Claude credential can be found.

    The SDK also reads an `ant auth login` profile, so a missing ANTHROPIC_API_KEY alone
    does not mean there are no credentials.
    """
    if not get_settings().ai_enabled:
        return False
    if any(os.environ.get(v) for v in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")):
        return True
    # A local `ant auth login` leaves a profile store; we only check that it exists.
    return (Path.home() / ".config" / "anthropic" / "credentials").is_dir()


@dataclass(frozen=True, slots=True)
class Image:
    png: bytes
    label: str = ""

    def block(self) -> dict[str, Any]:
        return {
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/png",
                "data": base64.standard_b64encode(self.png).decode("ascii"),
            },
        }


class ClaudeClient:
    """Thin, typed facade: `ask(system, prompt, images, schema) -> schema instance`."""

    def __init__(self, sdk: Any | None = None) -> None:
        settings = get_settings()
        self.model = settings.ai_model
        self.effort = settings.ai_effort
        self._sdk = sdk

    @property
    def sdk(self) -> Any:
        if self._sdk is None:
            if not ai_available():
                raise AIUnavailableError(
                    "No Claude credentials. Run `ant auth login` or set ANTHROPIC_API_KEY."
                )
            self._sdk = anthropic.Anthropic(max_retries=3, timeout=120.0)
        return self._sdk

    def ask(
        self,
        *,
        system: str,
        prompt: str,
        schema: type[T],
        images: list[Image] | None = None,
        max_tokens: int = 8_000,
    ) -> T:
        content: list[dict[str, Any]] = []
        for image in images or []:
            if image.label:
                content.append({"type": "text", "text": image.label})
            content.append(image.block())
        content.append({"type": "text", "text": prompt})

        response = self.sdk.beta.messages.parse(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": content}],
            output_config={"effort": self.effort},
            output_format=schema,
            betas=[_FALLBACK_BETA],
            fallbacks="default",
        )

        if response.stop_reason == "refusal":
            raise RuntimeError(f"Claude declined the request: {response.stop_details}")
        if response.stop_reason == "max_tokens":
            raise RuntimeError("Claude's answer was cut off by max_tokens")
        parsed = response.parsed_output
        if parsed is None:
            raise RuntimeError("Claude returned no structured output")
        log.debug(
            "AI call used %s input / %s output tokens",
            response.usage.input_tokens,
            response.usage.output_tokens,
        )
        return parsed  # type: ignore[no-any-return]
