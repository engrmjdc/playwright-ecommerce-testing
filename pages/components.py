"""Parts shared by every signed-in page: the header cart and the side menu."""

from __future__ import annotations

import time

from playwright.sync_api import Locator

from pages.base_page import BasePage, Target

_FULLY_IN_VIEW = """el => {
  const r = el.getBoundingClientRect();
  return r.width > 0 && r.left >= 0 && r.right <= innerWidth && r.top >= 0;
}"""


class SignedInPage(BasePage):
    CART_LINK = Target('[data-test="shopping-cart-link"]', "shopping cart icon in the header")
    MENU_OPEN = Target("#react-burger-menu-btn", "hamburger button that opens the side menu")
    LOGOUT = Target('[data-test="logout-sidebar-link"]', "Logout link in the side menu")
    RESET = Target('[data-test="reset-sidebar-link"]', "Reset App State link in the side menu")

    @property
    def title(self) -> Locator:
        return self.by_test_id("title")

    @property
    def cart_badge(self) -> Locator:
        return self.by_test_id("shopping-cart-badge")

    def open_cart(self) -> None:
        self.click(self.CART_LINK)

    @property
    def menu(self) -> Locator:
        return self.page.locator(".bm-menu-wrap")

    def open_menu(self) -> None:
        """Open the side menu and wait until its links are usable.

        Closed menu links are only slid off-screen, so "visible" is not a usable signal:
        the wrapper's aria-hidden is. The burger button is a toggle, and a slow click can
        still land late, so click once, wait the full timeout, and only then retry.
        """
        self.page.wait_for_load_state("load")
        logout = self.locator(self.LOGOUT)
        deadline = time.monotonic() + self.settings.action_timeout_ms / 1000
        last_click = 0.0
        while True:
            is_open = self.menu.get_attribute("aria-hidden") == "false"
            if is_open and logout.evaluate(_FULLY_IN_VIEW):
                return
            now = time.monotonic()
            if now > deadline:
                rect = logout.evaluate("el => JSON.stringify(el.getBoundingClientRect())")
                raise AssertionError(
                    f"Side menu did not open (open={is_open}, logout at {rect}, "
                    f"viewport {self.page.viewport_size})"
                )
            if not is_open and now - last_click > 3:  # never toggle twice in quick succession
                self.click(self.MENU_OPEN)
                last_click = now
            self.page.wait_for_timeout(100)

    def logout(self) -> None:
        self.open_menu()
        self.click(self.LOGOUT)

    def reset_app_state(self) -> None:
        self.open_menu()
        self.click(self.RESET)
