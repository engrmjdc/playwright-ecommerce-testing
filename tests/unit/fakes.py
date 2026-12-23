"""A stand-in for the Anthropic SDK, so the AI layer is tested offline and for free."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

from pydantic import BaseModel


@dataclass
class FakeSDK:
    answer: BaseModel | None
    stop_reason: str = "end_turn"
    calls: list[dict[str, Any]] = field(default_factory=list)

    @property
    def beta(self) -> Any:
        return SimpleNamespace(messages=SimpleNamespace(parse=self._parse))

    def _parse(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        return SimpleNamespace(
            stop_reason=self.stop_reason,
            stop_details={"category": "test"} if self.stop_reason == "refusal" else None,
            parsed_output=self.answer,
            usage=SimpleNamespace(input_tokens=10, output_tokens=5),
        )
