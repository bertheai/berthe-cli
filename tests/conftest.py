from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest
from typer.testing import CliRunner

from berthe_cli import _client

BASE_URL = "https://api.example.test/v1"
# Placeholder, not a real key.
LIVE_KEY = "sk-berthe-live-" + "x" * 24


@pytest.fixture(autouse=True)
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Never touch the real home directory, environment or network."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("BERTHE_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.delenv("BERTHE_API_KEY", raising=False)
    monkeypatch.delenv("BERTHE_API_URL", raising=False)
    monkeypatch.setattr(_client, "PREVIEW_LATENCY", (0.0, 0.0))
    monkeypatch.setattr(_client, "HTTP_CLIENT_FACTORY", None)
    yield tmp_path / "config"


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


Handler = Callable[[httpx.Request], httpx.Response]


@pytest.fixture
def mock_api(monkeypatch: pytest.MonkeyPatch) -> Callable[[Handler], list[httpx.Request]]:
    """Route live calls to ``handler`` and return the list of recorded requests."""

    def install(handler: Handler) -> list[httpx.Request]:
        seen: list[httpx.Request] = []

        def record(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            return handler(request)

        monkeypatch.setattr(
            _client,
            "HTTP_CLIENT_FACTORY",
            lambda: httpx.Client(transport=httpx.MockTransport(record)),
        )
        return seen

    return install
