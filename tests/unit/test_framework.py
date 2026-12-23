from __future__ import annotations

from decimal import Decimal

import pytest
from PIL import Image, ImageDraw

from framework.data import BACKPACK, FLEECE_JACKET, ONESIE, make_customer, order_total
from framework.visual import compare

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("products", "expected"),
    [
        ([ONESIE], (Decimal("7.99"), Decimal("0.64"), Decimal("8.63"))),
        ([BACKPACK, FLEECE_JACKET], (Decimal("79.98"), Decimal("6.40"), Decimal("86.38"))),
        ([], (Decimal("0"), Decimal("0.00"), Decimal("0.00"))),
    ],
)
def test_order_total_rounds_like_saucedemo(products: list, expected: tuple) -> None:  # type: ignore[type-arg]
    assert order_total(products) == expected


def test_customers_are_reproducible_with_a_seed() -> None:
    assert make_customer(seed=7) == make_customer(seed=7)


def _image(dot: bool = False, size: tuple[int, int] = (50, 50)) -> Image.Image:
    img = Image.new("RGB", size, "white")
    if dot:
        ImageDraw.Draw(img).rectangle((10, 10, 19, 19), fill="red")
    return img


def test_identical_images_do_not_differ() -> None:
    ratio, _ = compare(_image(), _image())
    assert ratio == 0


def test_a_changed_region_is_measured() -> None:
    ratio, diff = compare(_image(), _image(dot=True))
    assert ratio == pytest.approx(100 / 2500)
    assert diff is not None


def test_a_size_change_is_a_full_difference() -> None:
    assert compare(_image(), _image(size=(60, 50))) == (1.0, None)
