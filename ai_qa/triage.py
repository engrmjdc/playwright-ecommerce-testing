"""AI failure triage: turn a raw test failure into a classified, actionable diagnosis."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from pydantic import BaseModel, Field

from ai_qa.client import ClaudeClient, Image

SYSTEM = """\
You are a senior QA engineer triaging an automated end-to-end test failure for a web \
shop. You get the test's source, the pytest failure output, the page URL, console \
errors, an accessibility snapshot of the page at the moment of failure, and a screenshot.

Decide which category fits best:
- product_bug: the application behaves wrongly (wrong total, missing item, broken page)
- test_bug: the test's own logic or expectation is wrong
- selector_changed: the element exists but the test's locator no longer finds it
- test_data: the data or account the test relies on is wrong or in a bad state
- flaky_or_environment: timing, network, browser or CI infrastructure

Base every claim on the evidence given. Quote the specific lines, values or snapshot \
nodes that support it. If the evidence is not enough to be sure, say so and lower the \
confidence. Keep the summary to one sentence a developer can read in a CI log."""


class Category(StrEnum):
    PRODUCT_BUG = "product_bug"
    TEST_BUG = "test_bug"
    SELECTOR_CHANGED = "selector_changed"
    TEST_DATA = "test_data"
    FLAKY_OR_ENVIRONMENT = "flaky_or_environment"


class Triage(BaseModel):
    category: Category
    confidence: float = Field(ge=0, le=1)
    summary: str = Field(description="One sentence for the CI log")
    root_cause: str = Field(description="What most likely went wrong, and where")
    suggested_fix: str = Field(description="Concrete next step, with code if useful")
    evidence: list[str] = Field(description="Quoted lines or values that support this")


@dataclass(slots=True)
class FailureContext:
    test_id: str
    error: str
    source: str = ""
    url: str = ""
    console_errors: list[str] = field(default_factory=list)
    aria_snapshot: str = ""
    screenshot: bytes | None = None

    def prompt(self) -> str:
        console = "\n".join(self.console_errors[-20:]) or "(none)"
        return (
            f"Test: {self.test_id}\n"
            f"Page URL at failure: {self.url or '(no page)'}\n\n"
            f"Test source:\n```python\n{self.source[:6_000]}\n```\n\n"
            f"Failure output:\n```\n{self.error[-8_000:]}\n```\n\n"
            f"Browser console errors:\n{console}\n\n"
            f"Accessibility snapshot of the page:\n```yaml\n{self.aria_snapshot[:6_000]}\n```"
        )


def triage(ctx: FailureContext, client: ClaudeClient | None = None) -> Triage:
    images = (
        [Image(ctx.screenshot, "Screenshot at the moment of failure:")] if ctx.screenshot else []
    )
    return (client or ClaudeClient()).ask(
        system=SYSTEM, prompt=ctx.prompt(), schema=Triage, images=images
    )
