"""Typed run configuration, read from environment variables or a local `.env` file.

Nothing secret lives in the code: credentials, URLs and AI options all come from here.
"""

from __future__ import annotations

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class HealingMode(StrEnum):
    """What a page object does when one of its selectors stops matching."""

    OFF = "off"  # fail as usual
    SUGGEST = "suggest"  # fail, but put Claude's suggested selector in the error
    HEAL = "heal"  # continue with Claude's selector and record it as a warning


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    # Application under test
    base_url: str = "https://www.saucedemo.com"
    standard_user: str = "standard_user"
    locked_out_user: str = "locked_out_user"
    problem_user: str = "problem_user"
    user_password: SecretStr = SecretStr("secret_sauce")

    # Timeouts (ms)
    action_timeout_ms: int = 15_000
    expect_timeout_ms: int = 10_000

    # AI layer
    ai_enabled: bool = True
    ai_model: str = "claude-opus-5-5"
    ai_effort: str = Field(default="low", pattern="^(low|medium|high|xhigh|max)$")
    ai_max_triage: int = Field(default=5, ge=0)
    ai_healing_mode: HealingMode = HealingMode.SUGGEST

    # Output folders
    reports_dir: Path = ROOT / "reports"
    snapshots_dir: Path = ROOT / "tests" / "__snapshots__"

    def url(self, path: str = "/") -> str:
        return f"{self.base_url.rstrip('/')}/{path.lstrip('/')}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
