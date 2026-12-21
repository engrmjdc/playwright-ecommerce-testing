# AI-Assisted E-commerce Test Automation

[![Tests](https://github.com/engrmjdc/playwright-ecommerce-testing/actions/workflows/playwright-tests.yml/badge.svg)](https://github.com/engrmjdc/playwright-ecommerce-testing/actions/workflows/playwright-tests.yml)
[![Allure report](https://img.shields.io/badge/report-Allure-orange)](https://engrmjdc.github.io/playwright-ecommerce-testing/)
![Python](https://img.shields.io/badge/python-3.12%2B-blue)
![Playwright](https://img.shields.io/badge/Playwright-1.66-2EAD33)
![Claude](https://img.shields.io/badge/AI-Claude%20Opus%205.5-D97757)
![Ruff](https://img.shields.io/badge/lint-ruff-261230)
![mypy](https://img.shields.io/badge/types-mypy%20strict-2A6DB2)

An end-to-end test framework for [SauceDemo](https://www.saucedemo.com/) built with
**Python, Playwright and pytest**, with an **AI layer powered by Claude** that does
what a senior tester does when a suite goes red: explains *why* it failed, notices
broken screens, repairs drifted selectors, and drafts new test cases.

**47 end-to-end tests** across Chromium, Firefox, WebKit and a Pixel 7 emulation,
plus **24 offline unit tests** for the framework and AI layer.

---

## What makes it different

| Feature | What it does | Where |
|---|---|---|
| 🤖 **AI failure triage** | Every failed test is sent to Claude with its error, source, URL, console errors, accessibility snapshot and screenshot. Claude classifies it (product bug, test bug, selector change, test data, flaky/environment), names the root cause, and suggests a fix. The result goes into the HTML report, the Allure report and the GitHub Actions job summary. | [`ai_qa/triage.py`](ai_qa/triage.py), [`ai_qa/pytest_plugin.py`](ai_qa/pytest_plugin.py) |
| 👁️ **AI visual review** | Claude looks at a screen the way a human tester would and checks it against plain-language expectations ("the totals add up", "buttons don't overlap"). It catches *wrong* screens that have no baseline yet. | [`ai_qa/visual_review.py`](ai_qa/visual_review.py) |
| 🩹 **Self-healing locators** | When a selector stops matching, Claude gets the element's purpose and a digest of the page and proposes a replacement. The proposal is accepted only if it matches exactly one element. Every heal is logged and listed in the job summary, so it is never silent. | [`pages/base_page.py`](pages/base_page.py), [`ai_qa/healing.py`](ai_qa/healing.py) |
| 🧪 **AI test generator** | A CLI that opens a page, reads its accessibility tree, screenshot and the existing page objects, and drafts a prioritised scenario list plus a pytest module that follows this repo's conventions. Drafts go to `generated/` for human review. | [`ai_qa/generate.py`](ai_qa/generate.py) |
| 🖼️ **Visual regression** | Pixel-level comparison against committed baselines (per OS and browser), with diff images attached to the report. | [`framework/visual.py`](framework/visual.py) |
| ♿ **Accessibility** | axe-core scans against WCAG 2.2 A/AA on every key page. New violations fail the build. Known issues in the demo app are documented, not hidden. | [`tests/e2e/test_accessibility.py`](tests/e2e/test_accessibility.py) |
| 📊 **Live dashboard** | Results from every CI job are merged into one Allure report with history and published to GitHub Pages. | [Allure report](https://engrmjdc.github.io/playwright-ecommerce-testing/) |

All AI calls use **structured outputs** (Pydantic schemas), so nothing is parsed from free
text. The AI layer is **optional**: without credentials those features skip themselves
and the rest of the suite runs as usual.

## Architecture

```mermaid
flowchart LR
    subgraph Tests
        E2E[tests/e2e<br/>login · inventory · product · cart<br/>checkout · session · a11y · visual]
        UNIT[tests/unit<br/>fake Claude SDK, offline]
    end
    subgraph Framework
        PO[pages/<br/>Page Objects with named Targets]
        CFG[framework/config.py<br/>typed settings from .env]
        DATA[framework/data.py<br/>catalog · Faker customers]
        VIS[framework/visual.py<br/>pixel diff]
    end
    subgraph AI[ai_qa — Claude]
        TRI[triage]
        HEAL[self-healing]
        REV[visual review]
        GEN[test generator]
    end
    E2E --> PO --> HEAL
    E2E --> VIS
    E2E -- failure --> TRI
    E2E --> REV
    GEN -. drafts .-> E2E
    TRI --> R[HTML · Allure · GitHub job summary]
    HEAL --> R
```

## Test coverage

| Area | Scenarios |
|---|---|
| **Authentication** | Valid login · wrong credentials · missing username / password · locked-out user |
| **Inventory** | Full catalog with prices · sort by name A→Z / Z→A · price low→high / high→low |
| **Product detail** | Name, price, description and image for all 6 products · add to cart from the detail page |
| **Cart** | Add several items · remove in the cart · remove from inventory · persists across reload |
| **Checkout** | Complete order · **item total, 8% tax and grand total checked for 4 different carts** · required-field validation · cancel |
| **Session** | Logout · protected pages after logout · anonymous access redirects · Reset App State |
| **Accessibility** | axe-core on login, inventory, product, cart and checkout |
| **Visual** | Login, inventory, cart and checkout summary baselines |
| **AI (live)** | Claude reviews the checkout overview · Claude heals a renamed selector |

## Engineering practices

- **Page Object Model with named targets.** Every element has a selector *and* a
  purpose (`Target('[data-test="login-button"]', "button that submits the login form")`),
  which documents the page and makes self-healing possible.
- **Setup through the app's state, not the UI.** Signed-in tests set the session cookie
  and seed the cart in `localStorage`, so only the login tests go through the login form.
  That is faster and isolates failures.
- **Typed configuration.** `pydantic-settings` reads `.env` and environment variables.
  No URLs or credentials are hard-coded in tests.
- **Data-driven tests.** `pytest.mark.parametrize` with readable ids; realistic customers
  from Faker; prices from a single catalog; totals computed with `Decimal`.
- **Web-first assertions only.** `expect(...)` auto-waits. There are no sleeps.
- **Markers:** `smoke`, `regression`, `a11y`, `visual`, `ai`, `unit`.
- **Parallel and resilient.** `pytest-xdist` runs tests in parallel. CI retries a failure
  once, and the report flags any test that needed a retry as flaky.
- **Quality gates.** Ruff (lint and format), mypy in strict mode, pre-commit hooks, and
  unit tests that cover the AI layer with a fake SDK.
- **Reproducible environment.** `uv` with a lock file; Python 3.12+.

## Quick start

```bash
git clone https://github.com/engrmjdc/playwright-ecommerce-testing.git
cd playwright-ecommerce-testing

pip install uv                       # once
uv sync                              # creates .venv from uv.lock
uv run playwright install chromium   # add firefox webkit for cross-browser runs
uv run pre-commit install            # optional: lint and type-check on every commit
```

### Run the tests

```bash
uv run pytest                                   # everything (AI tests skip without credentials)
uv run pytest -m smoke                          # critical path only
uv run pytest tests/e2e -n auto                 # in parallel
uv run pytest --browser firefox --browser webkit
uv run pytest --device "Pixel 7" -m "not visual"
uv run pytest -m visual --update-snapshots      # re-record visual baselines on purpose
uv run pytest --headed --slowmo 300 -k checkout # watch it run
```

### Turn on the AI features

```bash
ant auth login            # browser sign-in to the Claude Console, or set ANTHROPIC_API_KEY
uv run pytest -m ai       # live AI checks
```

Settings (all optional) are listed in [`.env.example`](.env.example):

| Variable | Default | Meaning |
|---|---|---|
| `AI_MODEL` | `claude-opus-5-5` | Claude model used by every AI feature |
| `AI_EFFORT` | `low` | Reasoning effort: `low` … `max` |
| `AI_MAX_TRIAGE` | `5` | Maximum failures triaged per run, to keep cost predictable |
| `AI_HEALING_MODE` | `suggest` | `off` · `suggest` (fail with the proposed fix) · `heal` (continue and record) |

Generate draft tests for a page:

```bash
uv run python -m ai_qa.generate --path /cart.html --cart 4,0 --focus "quantity and removal"
```

## Reports

| Report | Where |
|---|---|
| pytest-html (self-contained) | `reports/report.html` |
| AI triage and self-healing summary | `reports/ai-triage.md`, and the GitHub Actions job summary |
| Allure dashboard | `npm ci && npm run report && npm run report:open`, or the [published report](https://engrmjdc.github.io/playwright-ecommerce-testing/) |
| Failure evidence (trace, video, screenshot) | `test-results/`; open a trace with `uv run playwright show-trace <trace.zip>` |

## Continuous integration

[`.github/workflows/playwright-tests.yml`](.github/workflows/playwright-tests.yml) runs on
every push and pull request to `main`, weekly, and on demand:

1. **Quality:** Ruff, format check, strict mypy, offline unit tests
2. **E2E matrix:** Chromium (incl. visual and AI checks), Firefox, WebKit, Pixel 7, in parallel
3. **Report:** merges every job's results into one Allure report with history
4. **Deploy:** publishes the report to GitHub Pages (on `main`)

[`update-visual-baselines.yml`](.github/workflows/update-visual-baselines.yml) is a manual
workflow that records the Linux baselines CI compares against.

**Repository setup (one time):** add an `ANTHROPIC_API_KEY` secret to enable the AI
features in CI, and set **Settings → Pages → Source** to **GitHub Actions**.

## Project structure

```text
├── ai_qa/                 # Claude integration
│   ├── client.py          #   typed wrapper: structured outputs, images, fallbacks
│   ├── triage.py          #   failure classification
│   ├── healing.py         #   selector repair
│   ├── visual_review.py   #   screenshot review
│   ├── generate.py        #   test-case generator CLI
│   └── pytest_plugin.py   #   evidence capture, reporting, job summary
├── framework/
│   ├── config.py          # typed settings (.env)
│   ├── data.py            # product catalog, Faker customers, order totals
│   └── visual.py          # pixel-diff fixture
├── pages/                 # Page Objects (BasePage with self-healing actions)
├── tests/
│   ├── e2e/               # browser tests
│   ├── unit/              # offline tests, fake Claude SDK
│   └── __snapshots__/     # visual baselines per OS and browser
├── .github/workflows/     # CI, Pages deploy, baseline updates
├── pyproject.toml         # deps, pytest, ruff, mypy
├── uv.lock
└── allurerc.mjs           # Allure 3 report config
```

## Test application

The application under test is [SauceDemo](https://www.saucedemo.com/), a public demo
shop. This repository is an independent portfolio project and is not affiliated with
Sauce Labs.

## Author

**Mack John Dela Cruz**

AI Test Engineer | Test Automation Engineer | Licensed Electronics Engineer

- [LinkedIn](https://www.linkedin.com/in/mackjohn-delacruz/)
- [GitHub](https://github.com/engrmjdc)
- Email: mjdelacruz.work@gmail.com
