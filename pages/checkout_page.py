from __future__ import annotations

from decimal import Decimal

from playwright.sync_api import Locator

from framework.data import Customer
from pages.base_page import Target
from pages.components import SignedInPage


class CheckoutInformationPage(SignedInPage):
    PATH = "/checkout-step-one.html"

    FIRST_NAME = Target('[data-test="firstName"]', "First Name field at checkout")
    LAST_NAME = Target('[data-test="lastName"]', "Last Name field at checkout")
    POSTAL_CODE = Target('[data-test="postalCode"]', "Zip/Postal Code field at checkout")
    CONTINUE = Target('[data-test="continue"]', "Continue button on the information step")

    @property
    def error_message(self) -> Locator:
        return self.by_test_id("error")

    def submit(self, customer: Customer) -> None:
        self.fill(self.FIRST_NAME, customer.first_name)
        self.fill(self.LAST_NAME, customer.last_name)
        self.fill(self.POSTAL_CODE, customer.postal_code)
        self.click(self.CONTINUE)


class CheckoutOverviewPage(SignedInPage):
    PATH = "/checkout-step-two.html"

    FINISH = Target('[data-test="finish"]', "Finish button that places the order")
    CANCEL = Target('[data-test="cancel"]', "Cancel button on the overview step")

    @property
    def names(self) -> Locator:
        return self.by_test_id("inventory-item-name")

    @property
    def payment_info(self) -> Locator:
        return self.by_test_id("payment-info-value")

    @property
    def shipping_info(self) -> Locator:
        return self.by_test_id("shipping-info-value")

    def _amount(self, test_id: str) -> Decimal:
        text = self.by_test_id(test_id).inner_text()
        return Decimal(text.rsplit("$", 1)[1])

    def item_total(self) -> Decimal:
        return self._amount("subtotal-label")

    def tax(self) -> Decimal:
        return self._amount("tax-label")

    def total(self) -> Decimal:
        return self._amount("total-label")

    def finish(self) -> None:
        self.click(self.FINISH)


class CheckoutCompletePage(SignedInPage):
    PATH = "/checkout-complete.html"

    BACK_HOME = Target('[data-test="back-to-products"]', "Back Home button after an order")

    @property
    def header(self) -> Locator:
        return self.by_test_id("complete-header")
