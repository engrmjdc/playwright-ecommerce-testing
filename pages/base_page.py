"""Base page object: named targets, actions with optional AI self-healing."""

from __future__ import annotations

import logging
import os
import warnings
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from playwright.sync_api import Locator, Page
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from framework.config import HealingMode, get_settings

if TYPE_CHECKING:
    from ai_qa.healing import HealSuggestion

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Target:
    """A selector plus a plain-language purpose. The purpose is what makes healing work."""

    selector: str
    purpose: str


class LocatorHealedWarning(UserWarning):
    """Emitted when a test only passed because a selector was healed."""


class BasePage:
    PATH = "/"

    def __init__(self, page: Page) -> None:
        self.page = page
        self.settings = get_settings()
        self._healed: dict[str, str] = {}

    # ------------------------------------------------------------ navigation
    @property
    def url(self) -> str:
        return self.settings.url(self.PATH)

    def open(self) -> None:
        self.page.goto(self.url)

    # ------------------------------------------------------------ locating
    def locator(self, target: Target) -> Locator:
        return self.page.locator(self._healed.get(target.selector, target.selector))

    def by_test_id(self, test_id: str) -> Locator:
        return self.page.locator(f'[data-test="{test_id}"]')

    # ------------------------------------------------------------ actions
    def click(self, target: Target) -> None:
        self._act(target, lambda loc, t: loc.click(timeout=t))

    def fill(self, target: Target, value: str) -> None:
        self._act(target, lambda loc, t: loc.fill(value, timeout=t))

    def select(self, target: Target, value: str) -> None:
        self._act(target, lambda loc, t: loc.select_option(value, timeout=t))

    def _act(self, target: Target, action: Callable[[Locator, float], object]) -> None:
        mode = self.settings.ai_healing_mode
        timeout = self.settings.action_timeout_ms
        try:
            action(self.locator(target), timeout)
        except PlaywrightTimeoutError as error:
            if mode is HealingMode.OFF or self.locator(target).count() > 0:
                raise  # the element exists, so this is not a selector problem
            suggestion = self._suggest(target)
            if suggestion is None:
                raise
            if mode is HealingMode.SUGGEST:
                raise AssertionError(
                    f"Selector {target.selector!r} ({target.purpose}) no longer matches. "
                    f"Claude suggests {suggestion.selector!r}: {suggestion.reasoning} "
                    f"Update the page object, or run with AI_HEALING_MODE=heal to continue."
                ) from error
            self._record_heal(target, suggestion)
            self._healed[target.selector] = suggestion.selector
            action(self.page.locator(suggestion.selector), self.settings.action_timeout_ms)

    def _suggest(self, target: Target) -> HealSuggestion | None:
        from ai_qa import client, healing  # noqa: PLC0415 - keep the AI layer optional

        if not client.ai_available():
            return None
        try:
            return healing.suggest_selector(self.page, target.selector, target.purpose)
        except Exception:  # a healing failure must never mask the real error
            log.exception("Self-healing call failed")
            return None

    def _record_heal(self, target: Target, suggestion: HealSuggestion) -> None:
        from ai_qa.healing import record_heal  # noqa: PLC0415

        test_id = os.environ.get("PYTEST_CURRENT_TEST", "unknown").split(" ")[0]
        record_heal(test_id, target.selector, target.purpose, suggestion, self.page.url)
        warnings.warn(
            f"Healed {target.selector!r} -> {suggestion.selector!r} "
            f"({suggestion.confidence:.0%}): {suggestion.reasoning}",
            LocatorHealedWarning,
            stacklevel=4,
        )
