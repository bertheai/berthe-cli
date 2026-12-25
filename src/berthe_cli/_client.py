"""Builds the berthe-python client from the resolved settings."""

from __future__ import annotations

from collections.abc import Callable

import httpx
from berthe import Berthe, Mode

from .config import Settings

# Seconds between preview stream chunks. Tests set it to (0, 0).
PREVIEW_LATENCY: tuple[float, float] = (0.02, 0.04)
# Tests replace this to route live calls through ``httpx.MockTransport``.
HTTP_CLIENT_FACTORY: Callable[[], httpx.Client] | None = None


def make_client(settings: Settings, *, mode: Mode = "auto", timeout: float = 30.0) -> Berthe:
    http_client = HTTP_CLIENT_FACTORY() if HTTP_CLIENT_FACTORY else None
    return Berthe(
        api_key=settings.api_key,
        base_url=settings.base_url,
        mode=mode,
        timeout=timeout,
        http_client=http_client,
        preview_latency=PREVIEW_LATENCY,
    )


def mask(key: str | None) -> str:
    if not key:
        return "(none)"
    if len(key) <= 12:
        return "…" + key[-2:]
    prefix = key[: key.rfind("-") + 1] if key.startswith("sk-") else key[:4]
    return f"{prefix}…{key[-4:]}"
