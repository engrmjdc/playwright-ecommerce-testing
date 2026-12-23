"""AI visual review: Claude looks at a screen the way a human tester would.

Pixel diffs catch *any* change; this catches *wrong* screens that have no baseline yet:
overlapping text, a broken image, a price that does not add up, a missing button.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from ai_qa.client import ClaudeClient, Image

SYSTEM = """\
You are a meticulous UI tester reviewing one screenshot of a web shop. Check it against \
the expectations you are given and against general quality: readable text, nothing \
overlapping or cut off, images loaded, consistent alignment, numbers that add up. Report \
only problems you can actually see in the screenshot, and say where they are. Do not \
report the shop's intentionally plain demo styling as a defect. Set passed to false only \
if there is at least one issue of severity major or critical."""


class Severity(StrEnum):
    MINOR = "minor"
    MAJOR = "major"
    CRITICAL = "critical"


class VisualIssue(BaseModel):
    severity: Severity
    description: str
    location: str = Field(description="Where on the screen, e.g. 'top-right header'")


class VisualReview(BaseModel):
    passed: bool
    summary: str
    expectations_met: list[str]
    issues: list[VisualIssue]

    def blocking(self) -> list[VisualIssue]:
        return [i for i in self.issues if i.severity is not Severity.MINOR]


def review_screenshot(
    png: bytes, screen: str, expectations: list[str], client: ClaudeClient | None = None
) -> VisualReview:
    bullet_list = "\n".join(f"- {e}" for e in expectations)
    return (client or ClaudeClient()).ask(
        system=SYSTEM,
        prompt=f"Screen: {screen}\nExpectations:\n{bullet_list}",
        schema=VisualReview,
        images=[Image(png, f"Screenshot of the {screen}:")],
    )
