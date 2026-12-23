"""Pixel-level visual regression against committed baselines (see framework/visual.py)."""

from __future__ import annotations

from collections.abc import Callable

import pytest
from playwright.sync_api import Page

from framework.data import BACKPACK, BIKE_LIGHT, Customer
from framework.visual import AssertSnapshot
from pages.cart_page import CartPage
from pages.checkout_page import CheckoutInformationPage
from pages.inventory_page import InventoryPage

pytestmark = pytest.mark.visual

STABLE_CUSTOMER = Customer("Ada", "Lovelace", "10001")  # fixed, so the screen is stable


def test_login_page_looks_right(page: Page, assert_snapshot: AssertSnapshot) -> None:
    page.goto("/")
    assert_snapshot(page, "login")


def test_inventory_looks_right(inventory: InventoryPage, assert_snapshot: AssertSnapshot) -> None:
    assert_snapshot(inventory.page, "inventory")


def test_cart_looks_right(
    sign_in: Callable[..., InventoryPage], assert_snapshot: AssertSnapshot
) -> None:
    cart = CartPage(sign_in(cart=(BACKPACK, BIKE_LIGHT)).page)
    cart.open()
    assert_snapshot(cart.page, "cart")


def test_checkout_overview_looks_right(
    sign_in: Callable[..., InventoryPage], assert_snapshot: AssertSnapshot
) -> None:
    cart = CartPage(sign_in(cart=(BACKPACK, BIKE_LIGHT)).page)
    cart.open()
    cart.checkout()
    CheckoutInformationPage(cart.page).submit(STABLE_CUSTOMER)
    assert_snapshot(
        cart.page.locator('[data-test="checkout-summary-container"]'), "checkout-overview-summary"
    )
