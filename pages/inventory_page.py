from __future__ import annotations

from decimal import Decimal
from enum import StrEnum

from playwright.sync_api import Locator

from framework.data import Product
from pages.base_page import Target
from pages.components import SignedInPage


class SortOption(StrEnum):
    NAME_ASC = "az"
    NAME_DESC = "za"
    PRICE_ASC = "lohi"
    PRICE_DESC = "hilo"


class InventoryPage(SignedInPage):
    PATH = "/inventory.html"

    SORT = Target('[data-test="product-sort-container"]', "product sort dropdown")

    @property
    def items(self) -> Locator:
        return self.by_test_id("inventory-item")

    @property
    def names(self) -> Locator:
        return self.by_test_id("inventory-item-name")

    @property
    def prices(self) -> Locator:
        return self.by_test_id("inventory-item-price")

    def sort_by(self, option: SortOption) -> None:
        self.select(self.SORT, option.value)

    def product_names(self) -> list[str]:
        return self.names.all_inner_texts()

    def product_prices(self) -> list[Decimal]:
        return [Decimal(text.removeprefix("$")) for text in self.prices.all_inner_texts()]

    def add_to_cart(self, *products: Product) -> None:
        for product in products:
            self.click(
                Target(
                    f'[data-test="add-to-cart-{product.slug}"]',
                    f"Add to cart button for {product.name}",
                )
            )

    def remove_button(self, product: Product) -> Locator:
        return self.by_test_id(f"remove-{product.slug}")

    def open_product(self, product: Product) -> None:
        self.click(
            Target(
                f'[data-test="item-{product.id}-title-link"]',
                f"title link that opens the {product.name} detail page",
            )
        )
