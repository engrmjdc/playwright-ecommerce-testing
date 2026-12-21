from __future__ import annotations

from playwright.sync_api import Locator

from framework.data import Product
from pages.base_page import Target
from pages.components import SignedInPage


class CartPage(SignedInPage):
    PATH = "/cart.html"

    CHECKOUT = Target('[data-test="checkout"]', "Checkout button on the cart page")
    CONTINUE_SHOPPING = Target('[data-test="continue-shopping"]', "Continue Shopping button")

    @property
    def items(self) -> Locator:
        return self.by_test_id("inventory-item")

    @property
    def names(self) -> Locator:
        return self.by_test_id("inventory-item-name")

    @property
    def quantities(self) -> Locator:
        return self.by_test_id("item-quantity")

    def remove(self, product: Product) -> None:
        self.click(
            Target(
                f'[data-test="remove-{product.slug}"]',
                f"Remove button for {product.name} in the cart",
            )
        )

    def checkout(self) -> None:
        self.click(self.CHECKOUT)
