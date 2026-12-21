"""pytest plugin: capture failure evidence, triage it with Claude, publish the results.

For each failed test it records the error, test source, URL, console errors, an
accessibility snapshot and a screenshot, then (when credentials exist) asks Claude to
classify it. Results land in the pytest-html report, the Allure report,
`reports/ai-triage.md`, and the GitHub Actions job summary.
"""

from __future__ import annotations

import contextlib
import inspect
import json
import logging
import os
import re
from collections.abc import Generator
from pathlib import Path
from typing import Any

import allure
import pytest
from playwright.sync_api import ConsoleMessage, Page

from ai_qa.client import ai_available
from ai_qa.triage import Category, FailureContext, Triage, triage
from framework.config import get_settings

log = logging.getLogger(__name__)

_CONSOLE_KEY = pytest.StashKey[list[str]]()
_ICONS = {
    Category.PRODUCT_BUG: "🐞",
    Category.TEST_BUG: "🧪",
    Category.SELECTOR_CHANGED: "🎯",
    Category.TEST_DATA: "🗃️",
    Category.FLAKY_OR_ENVIRONMENT: "🌩️",
}


def _triage_dir() -> Path:
    path = get_settings().reports_dir / "ai-triage"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _safe_name(test_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", test_id)[-150:]


@pytest.fixture(autouse=True)
def _capture_console(request: pytest.FixtureRequest) -> None:
    """Keep the browser's console errors so triage can see them."""
    if "page" not in request.fixturenames:
        return
    page: Page = request.getfixturevalue("page")
    errors: list[str] = []
    request.node.stash[_CONSOLE_KEY] = errors

    def on_console(msg: ConsoleMessage) -> None:
        if msg.type == "error":
            errors.append(msg.text)

    page.on("console", on_console)
    page.on("pageerror", lambda exc: errors.append(f"pageerror: {exc}"))


def _collect(item: pytest.Item, report: pytest.TestReport) -> FailureContext:
    ctx = FailureContext(test_id=item.nodeid, error=report.longreprtext)
    func = getattr(item, "function", None)
    if func is not None:
        with contextlib.suppress(OSError, TypeError):
            ctx.source = inspect.getsource(func)
    ctx.console_errors = list(item.stash.get(_CONSOLE_KEY, []))
    page = getattr(item, "funcargs", {}).get("page")
    if isinstance(page, Page) and not page.is_closed():
        try:
            ctx.url = page.url
            ctx.aria_snapshot = page.locator("body").aria_snapshot(timeout=3_000)
            ctx.screenshot = page.screenshot(full_page=True, timeout=5_000)
        except Exception:  # evidence is best-effort; never mask the real failure
            log.debug("Could not capture page evidence", exc_info=True)
    return ctx


def _render_markdown(test_id: str, result: Triage) -> str:
    icon = _ICONS.get(result.category, "•")
    evidence = "\n".join(f"  - `{e}`" for e in result.evidence[:5])
    return (
        f"### {icon} `{test_id}`\n"
        f"**{result.category.value}** ({result.confidence:.0%} confident): {result.summary}\n\n"
        f"- **Root cause:** {result.root_cause}\n"
        f"- **Suggested fix:** {result.suggested_fix}\n"
        f"- **Evidence:**\n{evidence}\n"
    )


def _attach(item: pytest.Item, report: pytest.TestReport, markdown: str) -> None:
    allure.attach(markdown, name="AI triage", attachment_type=allure.attachment_type.TEXT)
    try:
        import pytest_html  # noqa: PLC0415

        extras = getattr(report, "extras", [])
        html = markdown.replace("\n", "<br>")
        extras.append(pytest_html.extras.html(f"<div class='ai-triage'>{html}</div>"))
        setattr(report, "extras", extras)  # noqa: B010 - pytest-html reads this attribute
    except ImportError:
        pass
    item.user_properties.append(("ai_triage", markdown))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, Any, None]:
    outcome = yield
    report: pytest.TestReport = outcome.get_result()
    if report.when != "call" or not report.failed or hasattr(report, "wasxfail"):
        return
    # pytest-rerunfailures: only triage the final attempt.
    reruns = item.config.getoption("reruns", 0) or 0
    if getattr(item, "execution_count", 1) <= reruns:
        return

    out = _triage_dir()
    ctx = _collect(item, report)
    record: dict[str, Any] = {"test": item.nodeid, "url": ctx.url}

    settings = get_settings()
    already = len(list(out.glob("*.json")))
    if not ai_available():
        record["skipped"] = "no Claude credentials"
    elif already >= settings.ai_max_triage:
        record["skipped"] = f"AI_MAX_TRIAGE={settings.ai_max_triage} reached"
    else:
        try:
            result = triage(ctx)
            record["triage"] = result.model_dump(mode="json")
            _attach(item, report, _render_markdown(item.nodeid, result))
        except Exception as exc:
            log.warning("AI triage failed for %s: %s", item.nodeid, exc)
            record["skipped"] = f"triage error: {type(exc).__name__}"

    (out / f"{_safe_name(item.nodeid)}.json").write_text(
        json.dumps(record, indent=2), encoding="utf-8"
    )


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    if ai_available():
        return
    skip = pytest.mark.skip(reason="AI test: run `ant auth login` or set ANTHROPIC_API_KEY")
    for item in items:
        if "ai" in item.keywords:
            item.add_marker(skip)


def pytest_sessionstart(session: pytest.Session) -> None:
    if hasattr(session.config, "workerinput"):
        return  # xdist worker: the controller cleans up once
    out = _triage_dir()
    for old in out.glob("*.json"):
        old.unlink()
    (get_settings().reports_dir / "healing.jsonl").unlink(missing_ok=True)


def pytest_sessionfinish(session: pytest.Session) -> None:
    if hasattr(session.config, "workerinput"):
        return
    summary = build_summary()
    if summary is None:
        return
    reports = get_settings().reports_dir
    (reports / "ai-triage.md").write_text(summary, encoding="utf-8")
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with Path(step_summary).open("a", encoding="utf-8") as fh:
            fh.write(summary + "\n")


def build_summary() -> str | None:
    reports = get_settings().reports_dir
    records = [
        json.loads(p.read_text(encoding="utf-8")) for p in sorted(_triage_dir().glob("*.json"))
    ]
    heal_file = reports / "healing.jsonl"
    heals = (
        [
            json.loads(line)
            for line in heal_file.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        if heal_file.exists()
        else []
    )
    if not records and not heals:
        return None

    lines = ["## 🤖 AI test report", ""]
    if records:
        lines.append(f"**{len(records)} failing test(s)**")
        lines.append("")
        for rec in records:
            if "triage" in rec:
                lines.append(_render_markdown(rec["test"], Triage.model_validate(rec["triage"])))
            else:
                lines.append(f"### `{rec['test']}`\nAI triage skipped: {rec['skipped']}\n")
    if heals:
        lines += [
            "## 🩹 Self-healed locators (update these page objects)",
            "",
            "| Test | Broken | Healed | Confidence |",
            "|---|---|---|---|",
        ]
        lines += [
            f"| `{h['test']}` | `{h['broken_selector']}` | `{h['healed_selector']}` "
            f"| {h['confidence']:.0%} |"
            for h in heals
        ]
    return "\n".join(lines) + "\n"
