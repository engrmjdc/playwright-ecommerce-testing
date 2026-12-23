"""Offline tests for the Claude integration: request shape, error handling, reporting."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ai_qa import pytest_plugin
from ai_qa.client import ClaudeClient, Image
from ai_qa.triage import Category, FailureContext, Triage, triage
from ai_qa.visual_review import Severity, VisualIssue, VisualReview, review_screenshot
from framework.config import get_settings
from tests.unit.fakes import FakeSDK

pytestmark = pytest.mark.unit

TRIAGE = Triage(
    category=Category.PRODUCT_BUG,
    confidence=0.9,
    summary="Tax is rounded down",
    root_cause="Tax uses floor instead of half-up",
    suggested_fix="Round half-up",
    evidence=["Tax: $6.39", "expected 6.40"],
)


def test_client_sends_a_structured_request_with_images_first() -> None:
    sdk = FakeSDK(TRIAGE)
    result = ClaudeClient(sdk).ask(
        system="sys", prompt="why?", schema=Triage, images=[Image(b"\x89PNG", "Screenshot:")]
    )

    assert result is TRIAGE
    call = sdk.calls[0]
    assert call["model"] == get_settings().ai_model
    assert call["output_format"] is Triage
    assert call["fallbacks"] == "default"
    content = call["messages"][0]["content"]
    assert [block["type"] for block in content] == ["text", "image", "text"]
    assert content[1]["source"]["media_type"] == "image/png"
    assert content[-1]["text"] == "why?"


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_client_raises_on_unusable_answers(stop_reason: str) -> None:
    with pytest.raises(RuntimeError):
        ClaudeClient(FakeSDK(TRIAGE, stop_reason=stop_reason)).ask(
            system="s", prompt="p", schema=Triage
        )


def test_client_raises_when_nothing_was_parsed() -> None:
    with pytest.raises(RuntimeError, match="no structured output"):
        ClaudeClient(FakeSDK(None)).ask(system="s", prompt="p", schema=Triage)


def test_triage_prompt_carries_all_the_evidence() -> None:
    sdk = FakeSDK(TRIAGE)
    ctx = FailureContext(
        test_id="tests/e2e/test_checkout.py::test_totals",
        error="AssertionError: 6.39 != 6.40",
        source="def test_totals(): ...",
        url="https://www.saucedemo.com/checkout-step-two.html",
        console_errors=["TypeError: x is undefined"],
        aria_snapshot='- button "Finish"',
        screenshot=b"png",
    )
    assert triage(ctx, ClaudeClient(sdk)) is TRIAGE

    prompt = sdk.calls[0]["messages"][0]["content"][-1]["text"]
    for fragment in (
        "6.39 != 6.40",
        "def test_totals",
        "checkout-step-two",
        "TypeError",
        'button "Finish"',
    ):
        assert fragment in prompt
    assert any(b["type"] == "image" for b in sdk.calls[0]["messages"][0]["content"])


def test_visual_review_separates_blocking_issues() -> None:
    answer = VisualReview(
        passed=False,
        summary="Total is cut off",
        expectations_met=[],
        issues=[
            VisualIssue(severity=Severity.MINOR, description="tight padding", location="x"),
            VisualIssue(severity=Severity.MAJOR, description="total cut off", location="y"),
        ],
    )
    review = review_screenshot(b"png", "overview", ["shows a total"], ClaudeClient(FakeSDK(answer)))
    assert [i.description for i in review.blocking()] == ["total cut off"]


def test_summary_lists_triage_skips_and_heals(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "reports_dir", tmp_path)
    out = tmp_path / "ai-triage"
    out.mkdir()
    (out / "a.json").write_text(json.dumps({"test": "t::a", "triage": TRIAGE.model_dump()}))
    (out / "b.json").write_text(json.dumps({"test": "t::b", "skipped": "no Claude credentials"}))
    (tmp_path / "healing.jsonl").write_text(
        json.dumps(
            {
                "test": "t::c",
                "broken_selector": "#old",
                "healed_selector": "#new",
                "confidence": 0.8,
            }
        )
        + "\n"
    )

    summary = pytest_plugin.build_summary()

    assert summary is not None
    assert "**2 failing test(s)**" in summary
    assert "product_bug" in summary
    assert "Tax is rounded down" in summary
    assert "AI triage skipped: no Claude credentials" in summary
    assert "| `t::c` | `#old` | `#new` | 80% |" in summary


def test_summary_is_empty_for_a_green_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "reports_dir", tmp_path)
    assert pytest_plugin.build_summary() is None
