"""AI test-case generator.

    uv run python -m ai_qa.generate --path /cart.html --cart 4,0

Opens the page with Playwright, captures an accessibility snapshot, a screenshot and the
existing page objects, and asks Claude for (1) a prioritised list of test scenarios and
(2) a draft pytest module that follows this repository's conventions. The draft is
written to `generated/` for a person to review. It never lands in `tests/` on its own.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright
from pydantic import BaseModel, Field

from ai_qa.client import ClaudeClient, Image, ai_available
from framework.config import ROOT, get_settings

SYSTEM = """\
You are a test architect writing Playwright + pytest tests in Python for an existing \
framework. Follow its conventions exactly: page objects from `pages/`, `Target` \
selectors with a purpose string, the `sign_in` / `inventory` / `customer` fixtures from \
tests/conftest.py, `expect(...)` web-first assertions, `@pytest.mark.regression` (or \
smoke) on every test, `pytest.mark.parametrize` for data variations, and catalog \
products from `framework.data`. Prefer data-test selectors that appear in the snapshot. \
Do not duplicate scenarios that the existing tests already cover. Never use sleeps."""


class Scenario(BaseModel):
    title: str
    priority: str = Field(pattern="^(P1|P2|P3)$")
    kind: str = Field(description="positive, negative, edge, accessibility or security")
    steps: list[str]
    expected: str


class GeneratedSuite(BaseModel):
    scenarios: list[Scenario]
    module_name: str = Field(description="snake_case file name without .py, e.g. test_cart_x")
    pytest_code: str = Field(description="A complete pytest module for the P1 and P2 items")
    new_page_object_code: str = Field(
        description="Methods or Targets to add to page objects, or an empty string"
    )


def _read(paths: list[Path]) -> str:
    return "\n\n".join(f"# {p.relative_to(ROOT)}\n{p.read_text(encoding='utf-8')}" for p in paths)


def capture(path: str, cart: list[int]) -> tuple[str, bytes]:
    settings = get_settings()
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        context = browser.new_context(base_url=settings.base_url)
        context.add_cookies(
            [
                {
                    "name": "session-username",
                    "value": settings.standard_user,
                    "url": settings.base_url,
                }
            ]
        )
        page = context.new_page()
        page.goto("/inventory.html")
        if cart:
            page.evaluate("ids => localStorage.setItem('cart-contents', JSON.stringify(ids))", cart)
        page.goto(path)
        snapshot = page.locator("body").aria_snapshot()
        png = page.screenshot(full_page=True)
        browser.close()
    return snapshot, png


def generate(
    path: str, cart: list[int], focus: str, client: ClaudeClient | None = None
) -> GeneratedSuite:
    snapshot, png = capture(path, cart)
    context = _read(
        [
            *sorted((ROOT / "pages").glob("*.py")),
            ROOT / "tests" / "conftest.py",
            ROOT / "framework" / "data.py",
        ]
    )
    existing = "\n".join(sorted(p.stem for p in (ROOT / "tests" / "e2e").glob("test_*.py")))
    prompt = (
        f"Page under test: {path}\nFocus: {focus or 'broad coverage'}\n\n"
        f"Existing test modules:\n{existing}\n\nFramework code:\n{context}\n\n"
        f"Accessibility snapshot:\n```yaml\n{snapshot}\n```"
    )
    return (client or ClaudeClient()).ask(
        system=SYSTEM,
        prompt=prompt,
        schema=GeneratedSuite,
        images=[Image(png, f"Screenshot of {path}:")],
        max_tokens=16_000,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--path", default="/inventory.html", help="page path to analyse")
    parser.add_argument("--cart", default="", help="comma-separated item ids to pre-load")
    parser.add_argument("--focus", default="", help="what to concentrate on")
    parser.add_argument("--out", type=Path, default=ROOT / "generated")
    args = parser.parse_args(argv)

    if not ai_available():
        print(
            "No Claude credentials: run `ant auth login` or set ANTHROPIC_API_KEY.", file=sys.stderr
        )
        return 2
    cart = [int(i) for i in args.cart.split(",") if i.strip()]
    suite = generate(args.path, cart, args.focus)

    args.out.mkdir(parents=True, exist_ok=True)
    test_file = args.out / f"{suite.module_name}.py"
    test_file.write_text(suite.pytest_code, encoding="utf-8")
    (args.out / f"{suite.module_name}.scenarios.json").write_text(
        json.dumps([s.model_dump() for s in suite.scenarios], indent=2), encoding="utf-8"
    )
    if suite.new_page_object_code.strip():
        (args.out / f"{suite.module_name}.page_objects.py").write_text(
            suite.new_page_object_code, encoding="utf-8"
        )

    print(f"{len(suite.scenarios)} scenarios:")
    for s in suite.scenarios:
        print(f"  [{s.priority}] {s.kind:<13} {s.title}")
    print(
        f"\nDraft tests written to {test_file.relative_to(ROOT)}. Review before moving "
        "them into tests/e2e/."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
