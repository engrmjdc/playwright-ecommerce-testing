"""Test data: the product catalog and generated customers."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from faker import Faker

TAX_RATE = Decimal("0.08")


@dataclass(frozen=True, slots=True)
class Product:
    id: int  # SauceDemo's item id (inventory-item.html?id=N, cart-contents storage)
    slug: str  # the suffix SauceDemo uses in its data-test ids
    name: str
    price: Decimal


CATALOG: tuple[Product, ...] = (
    Product(4, "sauce-labs-backpack", "Sauce Labs Backpack", Decimal("29.99")),
    Product(0, "sauce-labs-bike-light", "Sauce Labs Bike Light", Decimal("9.99")),
    Product(1, "sauce-labs-bolt-t-shirt", "Sauce Labs Bolt T-Shirt", Decimal("15.99")),
    Product(5, "sauce-labs-fleece-jacket", "Sauce Labs Fleece Jacket", Decimal("49.99")),
    Product(2, "sauce-labs-onesie", "Sauce Labs Onesie", Decimal("7.99")),
    Product(
        3,
        "test.allthethings()-t-shirt-(red)",
        "Test.allTheThings() T-Shirt (Red)",
        Decimal("15.99"),
    ),
)

BACKPACK, BIKE_LIGHT, BOLT_SHIRT, FLEECE_JACKET, ONESIE, RED_SHIRT = CATALOG


def order_total(products: list[Product]) -> tuple[Decimal, Decimal, Decimal]:
    """Return (item total, tax, total) the way SauceDemo rounds them."""
    subtotal = sum((p.price for p in products), Decimal("0"))
    tax = (subtotal * TAX_RATE).quantize(Decimal("0.01"))
    return subtotal, tax, subtotal + tax


@dataclass(frozen=True, slots=True)
class Customer:
    first_name: str
    last_name: str
    postal_code: str


_faker = Faker()


def make_customer(seed: int | None = None) -> Customer:
    """A realistic, unique customer. Pass a seed to make a run reproducible."""
    if seed is not None:
        _faker.seed_instance(seed)
    return Customer(_faker.first_name(), _faker.last_name(), _faker.postcode())
