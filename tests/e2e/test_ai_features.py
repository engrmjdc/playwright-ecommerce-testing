"""Live AI checks. They call the Claude API, so they run only when credentials exist."""

from __future__ import annotations

import json
from collections.abc import Callable

import allure
import pytest
from playwright.sync_api import expect

from ai_qa.visual_review import review_screenshot
from framework.config import HealingMode, get_settings
from framework.data import BACKPACK, FLEECE_JACKET, Customer, order_total
from pages.base_page import LocatorHealedWarning, Target
from pages.cart_page import CartPage
from pages.checkout_page import CheckoutInformationPage
from pages.inventory_page import InventoryPage, SortOption

pytestmark = pytest.mark.ai


def test_ai_reviews_the_checkout_overview(sign_in: Callable[..., InventoryPage]) -> None:
    cart = CartPage(sign_in(cart=(BACKPACK, FLEECE_JACKET)).page)
    cart.open()
    cart.checkout()
    CheckoutInformationPage(cart.page).submit(Customer("Ada", "Lovelace", "10001"))
    items, tax, total = order_total([BACKPACK, FLEECE_JACKET])

    review = review_screenshot(
        cart.page.screenshot(full_page=True),
        "checkout overview page",
        [
            f"Lists exactly two items: {BACKPACK.name} and {FLEECE_JACKET.name}",
            f"Item total ${items}, tax ${tax}, total ${total}, and they add up",
            "Payment and shipping information are shown",
            "Cancel and Finish buttons are visible and not overlapping anything",
        ],
    )
    allure.attach(
        review.model_dump_json(indent=2),
        name="AI visual review",
        attachment_type=allure.attachment_type.JSON,
    )
    assert not review.blocking(), review.model_dump_json(indent=2)
    assert review.passed, review.summary


class _DriftedInventory(InventoryPage):
    """Simulates a release that renamed the sort dropdown's data-test id."""

    SORT = Target('[data-test="sort-products-select"]', "product sort dropdown")


def test_ai_heals_a_renamed_selector(
    inventory: InventoryPage, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "ai_healing_mode", HealingMode.HEAL)
    drifted = _DriftedInventory(inventory.page)

    with pytest.warns(LocatorHealedWarning):
        drifted.sort_by(SortOption.PRICE_DESC)

    prices = drifted.product_prices()
    assert prices == sorted(prices, reverse=True)
    expect(drifted.page.locator('[data-test="product-sort-container"]')).to_have_value("hilo")

    heals = (get_settings().reports_dir / "healing.jsonl").read_text(encoding="utf-8")
    last_heal = json.loads(heals.splitlines()[-1])
    assert last_heal["broken_selector"] == _DriftedInventory.SORT.selector
    assert last_heal["confidence"] >= 0.5
