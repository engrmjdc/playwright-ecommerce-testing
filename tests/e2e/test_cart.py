from __future__ import annotations

from collections.abc import Callable

import pytest
from playwright.sync_api import expect

from framework.data import BACKPACK, BIKE_LIGHT, FLEECE_JACKET
from pages.cart_page import CartPage
from pages.inventory_page import InventoryPage
from tests.conftest import cart_ids


@pytest.mark.smoke
def test_user_can_add_multiple_products(inventory: InventoryPage) -> None:
    inventory.add_to_cart(BACKPACK, BIKE_LIGHT)
    expect(inventory.cart_badge).to_have_text("2")

    inventory.open_cart()
    cart = CartPage(inventory.page)
    expect(inventory.page).to_have_url(cart.url)
    expect(cart.names).to_have_text([BACKPACK.name, BIKE_LIGHT.name])
    expect(cart.quantities).to_have_text(["1", "1"])


@pytest.mark.regression
def test_user_can_remove_a_product_in_the_cart(sign_in: Callable[..., InventoryPage]) -> None:
    inventory = sign_in(cart=(BACKPACK, BIKE_LIGHT))
    cart = CartPage(inventory.page)
    cart.open()
    expect(cart.items).to_have_count(2)

    cart.remove(BACKPACK)

    expect(cart.names).to_have_text([BIKE_LIGHT.name])
    expect(cart.cart_badge).to_have_text("1")
    assert cart_ids(cart.page) == [BIKE_LIGHT.id]


@pytest.mark.regression
def test_product_can_be_removed_from_the_inventory(sign_in: Callable[..., InventoryPage]) -> None:
    inventory = sign_in(cart=(FLEECE_JACKET,))
    expect(inventory.cart_badge).to_have_text("1")

    inventory.remove_button(FLEECE_JACKET).click()

    expect(inventory.cart_badge).to_be_hidden()
    assert cart_ids(inventory.page) == []


@pytest.mark.regression
def test_cart_survives_a_page_reload(inventory: InventoryPage) -> None:
    inventory.add_to_cart(BACKPACK)
    inventory.page.reload()

    expect(inventory.cart_badge).to_have_text("1")
    expect(inventory.remove_button(BACKPACK)).to_be_visible()
