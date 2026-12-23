"""Shared fixtures.

Signed-in tests skip the login form: they set SauceDemo's session cookie directly, and
seed the cart through localStorage. That is the UI-app equivalent of API-assisted setup,
and it keeps the login form itself covered by `test_login.py` only.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

import allure
import pytest
from playwright.sync_api import Page, expect

from framework.config import Settings, get_settings
from framework.data import Customer, Product, make_customer
from pages.inventory_page import InventoryPage

pytest_plugins = ["ai_qa.pytest_plugin", "framework.visual"]


@pytest.fixture(scope="session")
def settings() -> Settings:
    return get_settings()


@pytest.fixture(scope="session")
def browser_context_args(
    browser_context_args: dict[str, Any], settings: Settings
) -> dict[str, Any]:
    return {**browser_context_args, "base_url": settings.base_url}


@pytest.fixture(scope="session", autouse=True)
def _timeouts(settings: Settings) -> None:
    expect.set_options(timeout=settings.expect_timeout_ms)


@pytest.fixture(autouse=True)
def _report_device(pytestconfig: pytest.Config) -> None:
    """Keep emulated-device results apart: otherwise Allure counts them as Chromium retries."""
    if device := pytestconfig.getoption("--device"):
        allure.dynamic.parameter("device", device)


@pytest.fixture
def page(page: Page, settings: Settings) -> Page:
    page.set_default_timeout(settings.action_timeout_ms)
    page.set_default_navigation_timeout(settings.action_timeout_ms * 2)
    return page


@pytest.fixture
def sign_in(page: Page, settings: Settings) -> Callable[..., InventoryPage]:
    """Sign in as `user` without the login form, optionally with items already in the cart."""

    def _sign_in(user: str | None = None, cart: tuple[Product, ...] = ()) -> InventoryPage:
        url = urlparse(settings.base_url)
        page.context.add_cookies(
            [
                {
                    "name": "session-username",
                    "value": user or settings.standard_user,
                    "domain": url.hostname or "www.saucedemo.com",
                    "path": "/",
                    "expires": time.time() + 3_600,
                    "secure": url.scheme == "https",
                    "sameSite": "Lax",
                }
            ]
        )
        inventory = InventoryPage(page)
        inventory.open()
        expect(page).to_have_url(inventory.url)  # fail fast if the session was not accepted
        if cart:
            page.evaluate(
                "ids => localStorage.setItem('cart-contents', JSON.stringify(ids))",
                [p.id for p in cart],
            )
            page.reload()
            expect(inventory.cart_badge).to_have_text(str(len(cart)))
        return inventory

    return _sign_in


@pytest.fixture
def inventory(sign_in: Callable[..., InventoryPage]) -> InventoryPage:
    return sign_in()


@pytest.fixture
def customer() -> Customer:
    return make_customer()


def cart_ids(page: Page) -> list[int]:
    raw = page.evaluate("() => localStorage.getItem('cart-contents')")
    return list(json.loads(raw)) if raw else []
