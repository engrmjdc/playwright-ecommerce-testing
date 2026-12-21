from __future__ import annotations

from playwright.sync_api import Locator

from pages.base_page import Target
from pages.components import SignedInPage


class ProductPage(SignedInPage):
    PATH = "/inventory-item.html"

    ADD = Target('[data-test="add-to-cart"]', "Add to cart button on the product detail page")
    REMOVE = Target('[data-test="remove"]', "Remove button on the product detail page")
    BACK = Target('[data-test="back-to-products"]', "Back to products link")

    @property
    def name(self) -> Locator:
        # Scoped to the detail view: during navigation the inventory list is still rendered.
        return self.page.locator('.inventory_details_name[data-test="inventory-item-name"]')

    @property
    def price(self) -> Locator:
        return self.page.locator('.inventory_details_price[data-test="inventory-item-price"]')

    @property
    def description(self) -> Locator:
        return self.page.locator('.inventory_details_desc[data-test="inventory-item-desc"]')

    @property
    def image(self) -> Locator:
        return self.page.locator(".inventory_details_img")

    def add_to_cart(self) -> None:
        self.click(self.ADD)

    def back_to_products(self) -> None:
        self.click(self.BACK)
