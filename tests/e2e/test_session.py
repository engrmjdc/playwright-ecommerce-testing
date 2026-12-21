from __future__ import annotations

from collections.abc import Callable

import pytest
from playwright.sync_api import Page, expect

from framework.data import BACKPACK, BIKE_LIGHT
from pages.cart_page import CartPage
from pages.inventory_page import InventoryPage
from pages.login_page import LoginPage
from tests.conftest import cart_ids


@pytest.mark.smoke
def test_user_can_log_out(inventory: InventoryPage) -> None:
    inventory.logout()

    login = LoginPage(inventory.page)
    expect(inventory.page).to_have_url(login.url)
    expect(login.locator(login.SUBMIT)).to_be_visible()


@pytest.mark.regression
def test_signed_in_pages_are_protected_after_logout(inventory: InventoryPage) -> None:
    inventory.logout()
    inventory.open()

    login = LoginPage(inventory.page)
    expect(login.error_message).to_have_text(
        "Epic sadface: You can only access '/inventory.html' when you are logged in."
    )


@pytest.mark.regression
@pytest.mark.parametrize("path", ["/inventory.html", "/cart.html", "/checkout-step-one.html"])
def test_anonymous_visitors_are_sent_to_login(page: Page, path: str) -> None:
    page.goto(path)

    login = LoginPage(page)
    expect(page).to_have_url(login.url)
    expect(login.error_message).to_contain_text(f"You can only access '{path}'")


@pytest.mark.regression
def test_reset_app_state_empties_the_cart(sign_in: Callable[..., InventoryPage]) -> None:
    inventory = sign_in(cart=(BACKPACK, BIKE_LIGHT))
    expect(inventory.cart_badge).to_have_text("2")

    inventory.reset_app_state()

    expect(inventory.cart_badge).to_be_hidden()
    assert cart_ids(inventory.page) == []
    cart = CartPage(inventory.page)
    cart.open()
    expect(cart.items).to_have_count(0)
