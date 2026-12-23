from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal

import pytest
from playwright.sync_api import expect

from framework.data import CATALOG
from pages.inventory_page import InventoryPage, SortOption


@pytest.mark.smoke
def test_inventory_lists_the_full_catalog(inventory: InventoryPage) -> None:
    expect(inventory.items).to_have_count(len(CATALOG))
    shown = dict(zip(inventory.product_names(), inventory.product_prices(), strict=True))
    assert shown == {p.name: p.price for p in CATALOG}


SORTS: dict[SortOption, Callable[[list[str], list[Decimal]], bool]] = {
    SortOption.NAME_ASC: lambda names, _: names == sorted(names),
    SortOption.NAME_DESC: lambda names, _: names == sorted(names, reverse=True),
    SortOption.PRICE_ASC: lambda _, prices: prices == sorted(prices),
    SortOption.PRICE_DESC: lambda _, prices: prices == sorted(prices, reverse=True),
}


@pytest.mark.regression
@pytest.mark.parametrize("option", list(SORTS), ids=[o.name.lower() for o in SORTS])
def test_products_can_be_sorted(inventory: InventoryPage, option: SortOption) -> None:
    inventory.sort_by(option)

    names, prices = inventory.product_names(), inventory.product_prices()
    assert SORTS[option](names, prices), f"{option.name}: {list(zip(names, prices, strict=True))}"
