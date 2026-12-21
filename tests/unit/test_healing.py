"""Self-healing behaviour, against a local HTML page (a browser, but no network or AI)."""

from __future__ import annotations

from pathlib import Path

import pytest
from playwright.sync_api import Page

import ai_qa.client
import ai_qa.healing
from ai_qa.client import ClaudeClient
from ai_qa.healing import HealSuggestion, suggest_selector
from framework.config import HealingMode, get_settings
from pages.base_page import BasePage, LocatorHealedWarning, Target
from tests.unit.fakes import FakeSDK

pytestmark = pytest.mark.unit

HTML = """
<form>
  <input data-test="user-name" placeholder="Username">
  <button data-test="submit-login" onclick="this.textContent='clicked'; return false">Login</button>
  <button class="twin">A</button><button class="twin">B</button>
</form>
"""
BROKEN = Target('[data-test="login-button"]', "button that submits the login form")


@pytest.fixture
def local_page(page: Page, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Page:
    page.set_content(HTML)
    monkeypatch.setattr(get_settings(), "action_timeout_ms", 300)
    monkeypatch.setattr(get_settings(), "reports_dir", tmp_path)
    return page


def _fake_suggestion(monkeypatch: pytest.MonkeyPatch, selector: str | None) -> None:
    monkeypatch.setattr(ai_qa.client, "ai_available", lambda: True)
    suggestion = (
        None
        if selector is None
        else HealSuggestion(selector=selector, confidence=0.9, reasoning="same text and role")
    )
    monkeypatch.setattr(ai_qa.healing, "suggest_selector", lambda *a, **k: suggestion)


@pytest.mark.parametrize(
    ("selector", "accepted"),
    [
        ('[data-test="submit-login"]', True),
        (".twin", False),  # matches two elements
        ("#does-not-exist", False),
        ("", False),
    ],
)
def test_suggestions_must_match_exactly_one_element(
    local_page: Page, selector: str, accepted: bool
) -> None:
    sdk = FakeSDK(HealSuggestion(selector=selector, confidence=0.9, reasoning="r"))
    result = suggest_selector(local_page, BROKEN.selector, BROKEN.purpose, ClaudeClient(sdk))
    assert (result is not None) is accepted
    assert '"submit-login"' in sdk.calls[0]["messages"][0]["content"][-1]["text"]


def test_low_confidence_suggestions_are_ignored(local_page: Page) -> None:
    sdk = FakeSDK(
        HealSuggestion(selector='[data-test="submit-login"]', confidence=0.3, reasoning="a guess")
    )
    assert suggest_selector(local_page, BROKEN.selector, BROKEN.purpose, ClaudeClient(sdk)) is None


def test_heal_mode_continues_and_warns(local_page: Page, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "ai_healing_mode", HealingMode.HEAL)
    _fake_suggestion(monkeypatch, '[data-test="submit-login"]')
    page_object = BasePage(local_page)

    with pytest.warns(LocatorHealedWarning, match="submit-login"):
        page_object.click(BROKEN)

    assert local_page.locator('[data-test="submit-login"]').inner_text() == "clicked"
    assert "submit-login" in (get_settings().reports_dir / "healing.jsonl").read_text()


def test_suggest_mode_fails_with_the_fix_in_the_message(
    local_page: Page, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_healing_mode", HealingMode.SUGGEST)
    _fake_suggestion(monkeypatch, '[data-test="submit-login"]')

    with pytest.raises(AssertionError, match=r"Claude suggests '\[data-test=\"submit-login\"\]'"):
        BasePage(local_page).click(BROKEN)
    assert not (get_settings().reports_dir / "healing.jsonl").exists()


@pytest.mark.parametrize("mode", [HealingMode.OFF, HealingMode.HEAL])
def test_original_timeout_is_kept_when_healing_cannot_help(
    local_page: Page, monkeypatch: pytest.MonkeyPatch, mode: HealingMode
) -> None:
    monkeypatch.setattr(get_settings(), "ai_healing_mode", mode)
    _fake_suggestion(monkeypatch, None)

    with pytest.raises(Exception, match="Timeout"):
        BasePage(local_page).click(BROKEN)
