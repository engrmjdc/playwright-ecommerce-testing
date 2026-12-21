from __future__ import annotations

from playwright.sync_api import Locator

from pages.base_page import BasePage, Target


class LoginPage(BasePage):
    PATH = "/"

    USERNAME = Target('[data-test="username"]', "username text field on the login form")
    PASSWORD = Target('[data-test="password"]', "password field on the login form")
    SUBMIT = Target('[data-test="login-button"]', "button that submits the login form")

    @property
    def error_message(self) -> Locator:
        return self.by_test_id("error")

    def login(self, username: str, password: str) -> None:
        self.fill(self.USERNAME, username)
        self.fill(self.PASSWORD, password)
        self.click(self.SUBMIT)
