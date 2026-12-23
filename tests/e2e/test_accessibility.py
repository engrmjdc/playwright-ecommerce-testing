"""Automated accessibility scans with axe-core (WCAG 2.2 A/AA rules).

Every violation fails the test unless it is a known, documented issue in the demo app.
Known issues are still attached to the report, so they stay visible instead of forgotten.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import allure
import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Page

from framework.data import BACKPACK
from pages.inventory_page import InventoryPage

AXE = Axe()
AXE_OPTIONS = {
    "runOnly": {
        "type": "tag",
        "values": ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"],
    },
}

# SauceDemo is a third-party demo app, so these cannot be fixed here. Listed on purpose.
KNOWN_ISSUES = {
    "page-has-heading-one": "No <h1> on any page (the logo is a div)",
    "region": "Login page content is not inside landmark regions",
}


Violation = dict[str, Any]


def scan(page: Page, name: str) -> list[Violation]:
    results = AXE.run(page, options=AXE_OPTIONS)
    violations: list[Violation] = results.response["violations"]
    allure.attach(
        json.dumps(violations, indent=2),
        name=f"axe: {name}",
        attachment_type=allure.attachment_type.JSON,
    )
    return [v for v in violations if v["id"] not in KNOWN_ISSUES]


def describe(violations: list[Violation]) -> str:
    return "\n".join(
        f"- [{v['impact']}] {v['id']}: {v['help']} ({len(v['nodes'])} node(s)) {v['helpUrl']}"
        for v in violations
    )


@pytest.mark.a11y
def test_login_page_is_accessible(page: Page) -> None:
    page.goto("/")
    new = scan(page, "login")
    assert not new, f"New accessibility violations on the login page:\n{describe(new)}"


@pytest.mark.a11y
@pytest.mark.parametrize(
    "path",
    ["/inventory.html", "/inventory-item.html?id=4", "/cart.html", "/checkout-step-one.html"],
)
def test_signed_in_page_is_accessible(sign_in: Callable[..., InventoryPage], path: str) -> None:
    inventory = sign_in(cart=(BACKPACK,))
    inventory.page.goto(path)
    new = scan(inventory.page, path)
    assert not new, f"New accessibility violations on {path}:\n{describe(new)}"
