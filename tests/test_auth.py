from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import pytest
from typer.testing import CliRunner

from berthe_cli import config
from berthe_cli.main import app

from .conftest import BASE_URL, LIVE_KEY


def test_login_writes_private_config(runner: CliRunner, isolated: Path) -> None:
    result = runner.invoke(
        app, ["auth", "login", "--api-key", LIVE_KEY, "--base-url", BASE_URL + "/"]
    )
    assert result.exit_code == 0, result.output
    assert LIVE_KEY not in result.output
    assert "sk-berthe-live-…xxxx" in result.output
    path = isolated / "config.toml"
    assert path.exists()
    assert config.read_file() == {"api_key": LIVE_KEY, "base_url": BASE_URL}
    if sys.platform != "win32":
        assert stat.S_IMODE(os.stat(path).st_mode) == 0o600


def test_login_prompts_with_hidden_input(runner: CliRunner) -> None:
    result = runner.invoke(app, ["auth", "login"], input=LIVE_KEY + "\n")
    assert result.exit_code == 0, result.output
    assert LIVE_KEY not in result.output
    assert config.read_file()["api_key"] == LIVE_KEY
    assert "No API URL set yet" in result.output


def test_login_keeps_existing_url(runner: CliRunner) -> None:
    runner.invoke(app, ["auth", "login", "--api-key", LIVE_KEY, "--base-url", BASE_URL])
    runner.invoke(app, ["auth", "login", "--api-key", LIVE_KEY + "2"])
    assert config.read_file() == {"api_key": LIVE_KEY + "2", "base_url": BASE_URL}


def test_login_warns_about_preview_keys(runner: CliRunner) -> None:
    result = runner.invoke(app, ["auth", "login", "--api-key", "sk-berthe-preview-abc"])
    assert result.exit_code == 0
    assert "preview" in result.output


def test_login_rejects_whitespace(runner: CliRunner) -> None:
    result = runner.invoke(app, ["auth", "login", "--api-key", "sk-berthe-live-a b"])
    assert result.exit_code == 2
    assert not config.config_path().exists()


def test_logout(runner: CliRunner) -> None:
    runner.invoke(app, ["auth", "login", "--api-key", LIVE_KEY])
    result = runner.invoke(app, ["auth", "logout"])
    assert result.exit_code == 0
    assert "Removed" in result.output
    assert not config.config_path().exists()
    assert "Nothing to remove" in runner.invoke(app, ["auth", "logout"]).output


def test_status_preview_by_default(runner: CliRunner) -> None:
    result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 0
    assert "Mode:    preview" in result.output


def test_status_live_from_file(runner: CliRunner) -> None:
    runner.invoke(app, ["auth", "login", "--api-key", LIVE_KEY, "--base-url", BASE_URL])
    result = runner.invoke(app, ["auth", "status"])
    assert "Mode:    live" in result.output
    assert LIVE_KEY not in result.output
    assert "config.toml" in result.output


def test_environment_overrides_file(runner: CliRunner, monkeypatch: pytest.MonkeyPatch) -> None:
    runner.invoke(app, ["auth", "login", "--api-key", LIVE_KEY, "--base-url", BASE_URL])
    monkeypatch.setenv("BERTHE_API_URL", "https://other.example.test/v1")
    settings = config.resolve()
    assert settings.base_url == "https://other.example.test/v1"
    assert settings.base_url_source == "$BERTHE_API_URL"
    assert settings.api_key == LIVE_KEY
    assert config.resolve(base_url="https://opt.example.test/v1").base_url_source == "option"


def test_unreadable_config(runner: CliRunner, isolated: Path) -> None:
    isolated.mkdir(parents=True)
    (isolated / "config.toml").write_text("not = [valid", encoding="utf-8")
    result = runner.invoke(app, ["auth", "status"])
    assert result.exit_code == 2
    assert "Cannot read" in result.output


def test_values_with_quotes_round_trip(runner: CliRunner) -> None:
    config.write_file({"api_key": 'sk-berthe-live-a"b\\c'})
    assert config.read_file()["api_key"] == 'sk-berthe-live-a"b\\c'
