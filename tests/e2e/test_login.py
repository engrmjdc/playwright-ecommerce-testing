from __future__ import annotations

import pytest
from playwright.sync_api import Page, expect

from framework.config import Settings
from pages.inventory_page import InventoryPage
from pages.login_page import LoginPage


@pytest.fixture
def login_page(page: Page) -> LoginPage:
    login = LoginPage(page)
    login.open()
    return login


@pytest.mark.smoke
def test_standard_user_can_log_in(login_page: LoginPage, settings: Settings) -> None:
    login_page.login(settings.standard_user, settings.user_password.get_secret_value())

    inventory = InventoryPage(login_page.page)
    expect(login_page.page).to_have_url(inventory.url)
    expect(inventory.title).to_have_text("Products")


@pytest.mark.regression
@pytest.mark.parametrize(
    ("username", "password", "expected_error"),
    [
        pytest.param(
            "invalid_user",
            "invalid_password",
            "Epic sadface: Username and password do not match any user in this service",
            id="wrong-credentials",
        ),
        pytest.param(
            "", "secret_sauce", "Epic sadface: Username is required", id="missing-username"
        ),
        pytest.param(
            "standard_user", "", "Epic sadface: Password is required", id="missing-password"
        ),
    ],
)
def test_login_is_rejected(
    login_page: LoginPage, username: str, password: str, expected_error: str
) -> None:
    login_page.login(username, password)

    expect(login_page.error_message).to_have_text(expected_error)
    expect(login_page.page).to_have_url(login_page.url)


@pytest.mark.regression
def test_locked_out_user_is_blocked(login_page: LoginPage, settings: Settings) -> None:
    login_page.login(settings.locked_out_user, settings.user_password.get_secret_value())

    expect(login_page.error_message).to_have_text(
        "Epic sadface: Sorry, this user has been locked out."
    )
