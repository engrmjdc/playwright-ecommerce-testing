"""Visual regression: compare screenshots with committed baselines, pixel by pixel.

Baselines live in `tests/__snapshots__/<platform>-<browser>/`, because font rendering
differs between operating systems. A missing baseline is recorded and the test is skipped
with a note; `--update-snapshots` rewrites them on purpose.
"""

from __future__ import annotations

import io
import sys
from collections.abc import Callable
from pathlib import Path

import allure
import pytest
from PIL import Image
from pixelmatch.contrib.PIL import pixelmatch
from playwright.sync_api import Locator, Page

from framework.config import get_settings

AssertSnapshot = Callable[..., None]


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--update-snapshots",
        action="store_true",
        help="Rewrite visual baselines instead of comparing against them",
    )


def compare(
    baseline: Image.Image, actual: Image.Image, threshold: float = 0.1
) -> tuple[float, Image.Image | None]:
    """Return (share of pixels that differ, diff image). Size changes count as 100%."""
    if baseline.size != actual.size:
        return 1.0, None
    diff = Image.new("RGBA", baseline.size)
    changed = pixelmatch(
        baseline.convert("RGBA"), actual.convert("RGBA"), diff, threshold=threshold, includeAA=False
    )
    return changed / (baseline.width * baseline.height), diff


_SETTLE_IMAGES_JS = """async () => {
  const imgs = [...document.images];
  imgs.forEach(img => { img.loading = "eager"; });
  await Promise.all(imgs.map(img => img.decode().catch(() => undefined)));
}"""


def settle_images(page: Page) -> None:
    """Load lazy images and wait until every image is decoded, so screenshots are stable."""
    page.wait_for_load_state("load")
    page.evaluate(_SETTLE_IMAGES_JS)


@pytest.fixture
def assert_snapshot(request: pytest.FixtureRequest, browser_name: str) -> AssertSnapshot:
    settings = get_settings()
    folder = settings.snapshots_dir / f"{sys.platform}-{browser_name}"
    update = bool(request.config.getoption("--update-snapshots"))

    def _assert(
        target: Page | Locator,
        name: str,
        *,
        mask: list[Locator] | None = None,
        max_diff_ratio: float = 0.002,
    ) -> None:
        page = target if isinstance(target, Page) else target.page
        settle_images(page)
        png = target.screenshot(animations="disabled", mask=mask or [])
        baseline_path = folder / f"{name}.png"
        if update or not baseline_path.exists():
            folder.mkdir(parents=True, exist_ok=True)
            baseline_path.write_bytes(png)
            if not update:
                pytest.skip(f"Recorded new visual baseline {baseline_path.name}; commit it")
            return

        actual = Image.open(io.BytesIO(png))
        ratio, diff = compare(Image.open(baseline_path), actual)
        if ratio <= max_diff_ratio:
            return

        out: Path = settings.reports_dir / "visual" / folder.name
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{name}-actual.png").write_bytes(png)
        allure.attach(
            baseline_path.read_bytes(),
            name=f"{name} baseline",
            attachment_type=allure.attachment_type.PNG,
        )
        allure.attach(png, name=f"{name} actual", attachment_type=allure.attachment_type.PNG)
        if diff is not None:
            diff.save(out / f"{name}-diff.png")
            allure.attach(
                (out / f"{name}-diff.png").read_bytes(),
                name=f"{name} diff",
                attachment_type=allure.attachment_type.PNG,
            )
        pytest.fail(
            f"{name}: {ratio:.2%} of pixels differ from the baseline "
            f"(allowed {max_diff_ratio:.2%}). See {out}"
        )

    return _assert
