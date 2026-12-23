from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import pytest
from playwright.sync_api import expect

from framework.data import (
    BACKPACK,
    BIKE_LIGHT,
    BOLT_SHIRT,
    CATALOG,
    FLEECE_JACKET,
    ONESIE,
    Customer,
    Product,
    order_total,
)
from pages.cart_page import CartPage
from pages.checkout_page import (
    CheckoutCompletePage,
    CheckoutInformationPage,
    CheckoutOverviewPage,
)
from pages.inventory_page import InventoryPage


def start_checkout(
    sign_in: Callable[..., InventoryPage], *products: Product
) -> CheckoutInformationPage:
    inventory = sign_in(cart=products)
    cart = CartPage(inventory.page)
    cart.open()
    cart.checkout()
    info = CheckoutInformationPage(inventory.page)
    expect(info.page).to_have_url(info.url)
    return info


@pytest.mark.smoke
def test_user_can_place_an_order(sign_in: Callable[..., InventoryPage], customer: Customer) -> None:
    info = start_checkout(sign_in, BACKPACK)
    info.submit(customer)

    overview = CheckoutOverviewPage(info.page)
    expect(overview.page).to_have_url(overview.url)
    expect(overview.names).to_have_text([BACKPACK.name])
    expect(overview.payment_info).to_have_text("SauceCard #31337")
    expect(overview.shipping_info).to_have_text("Free Pony Express Delivery!")

    overview.finish()
    complete = CheckoutCompletePage(info.page)
    expect(complete.page).to_have_url(complete.url)
    expect(complete.header).to_have_text("Thank you for your order!")
    expect(complete.cart_badge).to_be_hidden()


@pytest.mark.regression
@pytest.mark.parametrize(
    "products",
    [
        pytest.param((ONESIE,), id="single-cheapest"),
        pytest.param((BACKPACK, FLEECE_JACKET), id="two-items"),
        pytest.param((BIKE_LIGHT, BOLT_SHIRT, ONESIE), id="three-items"),
        pytest.param(CATALOG, id="whole-catalog"),
    ],
)
def test_order_totals_are_calculated_correctly(
    sign_in: Callable[..., InventoryPage], customer: Customer, products: tuple[Product, ...]
) -> None:
    info = start_checkout(sign_in, *products)
    info.submit(customer)

    overview = CheckoutOverviewPage(info.page)
    expect(overview.page).to_have_url(overview.url)
    expected_items, expected_tax, expected_total = order_total(list(products))
    assert overview.item_total() == expected_items
    assert overview.tax() == expected_tax
    assert overview.total() == expected_total


@pytest.mark.regression
@pytest.mark.parametrize(
    ("field", "expected_error"),
    [
        pytest.param("first_name", "Error: First Name is required", id="first-name"),
        pytest.param("last_name", "Error: Last Name is required", id="last-name"),
        pytest.param("postal_code", "Error: Postal Code is required", id="postal-code"),
    ],
)
def test_checkout_requires_customer_information(
    sign_in: Callable[..., InventoryPage], customer: Customer, field: str, expected_error: str
) -> None:
    info = start_checkout(sign_in, BACKPACK)
    info.submit(replace(customer, **{field: ""}))

    expect(info.error_message).to_have_text(expected_error)
    expect(info.page).to_have_url(info.url)


@pytest.mark.regression
def test_cancelling_the_overview_returns_to_the_inventory(
    sign_in: Callable[..., InventoryPage], customer: Customer
) -> None:
    info = start_checkout(sign_in, BACKPACK)
    info.submit(customer)

    overview = CheckoutOverviewPage(info.page)
    # Both checkout steps have a data-test="cancel" button, and the URL changes before step two
    # renders: wait for its Finish button so the click cannot land on step one.
    expect(overview.page).to_have_url(overview.url)
    expect(overview.locator(overview.FINISH)).to_be_visible()
    overview.click(overview.CANCEL)

    inventory = InventoryPage(info.page)
    expect(inventory.page).to_have_url(inventory.url)
    expect(inventory.cart_badge).to_have_text("1")
