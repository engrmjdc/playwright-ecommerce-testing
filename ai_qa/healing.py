"""Self-healing locators.

When a page object's selector no longer matches, Claude is shown a compact digest of the
elements on the page plus what the element is *for*, and proposes a replacement. The
proposal is only accepted if it matches exactly one element, and every heal is written to
`reports/healing.jsonl` so a person updates the page object. A heal never hides silently.
"""

from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from typing import Any

from playwright.sync_api import Page
from pydantic import BaseModel, Field

from ai_qa.client import ClaudeClient
from framework.config import get_settings

_DIGEST_JS = """
() => {
  const pick = 'a,button,input,select,textarea,[role],[data-test],[id],h1,h2,h3,label';
  return [...document.querySelectorAll(pick)].slice(0, 400).map(el => ({
    tag: el.tagName.toLowerCase(),
    id: el.id || undefined,
    dataTest: el.getAttribute('data-test') || undefined,
    name: el.getAttribute('name') || undefined,
    type: el.getAttribute('type') || undefined,
    role: el.getAttribute('role') || undefined,
    ariaLabel: el.getAttribute('aria-label') || undefined,
    placeholder: el.getAttribute('placeholder') || undefined,
    text: (el.innerText || el.value || '').trim().slice(0, 60) || undefined,
  }));
}
"""

SYSTEM = (
    "You repair broken UI test selectors. You are given the selector that stopped "
    "matching, what the element is for, and a digest of the elements now on the page. "
    "Pick the single element that serves the same purpose and return a CSS selector for "
    "it, preferring stable hooks in this order: data-test, id, name, aria-label, role "
    "with text. If no element clearly serves that purpose, return an empty selector and "
    "confidence 0. Never invent attributes that are not in the digest."
)


class HealSuggestion(BaseModel):
    selector: str = Field(description="CSS selector for the replacement, or empty")
    confidence: float = Field(ge=0, le=1)
    reasoning: str = Field(description="One or two sentences on why this element")


_lock = threading.Lock()


def page_digest(page: Page) -> list[dict[str, Any]]:
    digest: list[dict[str, Any]] = page.evaluate(_DIGEST_JS)
    return [{k: v for k, v in item.items() if v is not None} for item in digest]


def suggest_selector(
    page: Page, broken: str, purpose: str, client: ClaudeClient | None = None
) -> HealSuggestion | None:
    """Ask Claude for a replacement and keep it only if it matches exactly one element."""
    client = client or ClaudeClient()
    prompt = (
        f"Broken selector: {broken}\n"
        f"Element purpose: {purpose}\n"
        f"Page URL: {page.url}\n"
        f"Elements on the page (JSON):\n{json.dumps(page_digest(page), indent=None)}"
    )
    suggestion = client.ask(system=SYSTEM, prompt=prompt, schema=HealSuggestion, max_tokens=2_000)
    if not suggestion.selector or suggestion.confidence < 0.5:
        return None
    if page.locator(suggestion.selector).count() != 1:
        return None
    return suggestion


def record_heal(
    test_id: str, broken: str, purpose: str, suggestion: HealSuggestion, url: str
) -> None:
    reports = get_settings().reports_dir
    reports.mkdir(parents=True, exist_ok=True)
    event = {
        "time": datetime.now(UTC).isoformat(timespec="seconds"),
        "test": test_id,
        "url": url,
        "purpose": purpose,
        "broken_selector": broken,
        "healed_selector": suggestion.selector,
        "confidence": suggestion.confidence,
        "reasoning": suggestion.reasoning,
    }
    with _lock, (reports / "healing.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event) + "\n")
