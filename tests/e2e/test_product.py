from __future__ import annotations

import pytest
from playwright.sync_api import expect

from framework.data import CATALOG, Product
from pages.inventory_page import InventoryPage
from pages.product_page import ProductPage


@pytest.mark.regression
@pytest.mark.parametrize("product", CATALOG, ids=[p.slug for p in CATALOG])
def test_product_page_matches_the_catalog(inventory: InventoryPage, product: Product) -> None:
    inventory.open_product(product)

    detail = ProductPage(inventory.page)
    expect(inventory.page).to_have_url(f"{detail.url}?id={product.id}")
    expect(detail.name).to_have_text(product.name)
    expect(detail.price).to_have_text(f"${product.price}")
    expect(detail.description).not_to_be_empty()
    expect(detail.image).to_be_visible()


@pytest.mark.smoke
def test_product_can_be_added_from_its_page(inventory: InventoryPage) -> None:
    product = CATALOG[0]
    inventory.open_product(product)
    detail = ProductPage(inventory.page)

    detail.add_to_cart()
    expect(detail.cart_badge).to_have_text("1")
    expect(detail.locator(detail.REMOVE)).to_be_visible()

    detail.back_to_products()
    expect(inventory.remove_button(product)).to_be_visible()
