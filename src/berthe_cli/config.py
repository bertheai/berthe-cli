"""Where the CLI finds its URL and key.

Precedence, highest first: command-line options, environment variables
(``BERTHE_API_URL``, ``BERTHE_API_KEY``), then the config file written by
``berthe auth login`` (``~/.berthe/config.toml``, or ``$BERTHE_CONFIG_DIR/config.toml``).
"""

from __future__ import annotations

import contextlib
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:  # pragma: no cover
    import tomli as tomllib

ENV_API_KEY = "BERTHE_API_KEY"
ENV_API_URL = "BERTHE_API_URL"
ENV_CONFIG_DIR = "BERTHE_CONFIG_DIR"
PROFILE = "default"


def config_dir() -> Path:
    override = os.environ.get(ENV_CONFIG_DIR)
    return Path(override).expanduser() if override else Path.home() / ".berthe"


def config_path() -> Path:
    return config_dir() / "config.toml"


@dataclass(frozen=True)
class Settings:
    """Resolved connection settings. ``*_source`` says where each value came from."""

    api_key: str | None
    base_url: str | None
    api_key_source: str
    base_url_source: str


def read_file() -> dict[str, str]:
    """Return the ``[default]`` table of the config file, or ``{}``."""
    path = config_path()
    try:
        data: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise ConfigError(f"Cannot read {path}: {exc}") from exc
    table = data.get(PROFILE, {})
    if not isinstance(table, dict):
        return {}
    return {k: v for k, v in table.items() if isinstance(v, str) and v}


def _toml_string(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    escaped = "".join(c if c.isprintable() else f"\\u{ord(c):04x}" for c in escaped)
    return f'"{escaped}"'


def write_file(values: dict[str, str]) -> Path:
    """Write the ``[default]`` table, readable by the current user only (0600 on POSIX)."""
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        path.parent.chmod(0o700)
    lines = ["# Written by `berthe auth login`. Keep this file private.", f"[{PROFILE}]"]
    lines += [f"{key} = {_toml_string(value)}" for key, value in sorted(values.items()) if value]
    # Create the file with restrictive permissions before writing the key into it.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    with contextlib.suppress(OSError):
        path.chmod(0o600)
    return path


def delete_file() -> bool:
    path = config_path()
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    return True


def resolve(api_key: str | None = None, base_url: str | None = None) -> Settings:
    file_values = read_file()

    def pick(option: str | None, env: str, key: str) -> tuple[str | None, str]:
        if option:
            return option, "option"
        if os.environ.get(env):
            return os.environ[env], f"${env}"
        if file_values.get(key):
            return file_values[key], str(config_path())
        return None, "not set"

    key, key_source = pick(api_key, ENV_API_KEY, "api_key")
    url, url_source = pick(base_url, ENV_API_URL, "base_url")
    return Settings(
        api_key=key, base_url=url, api_key_source=key_source, base_url_source=url_source
    )


class ConfigError(Exception):
    """The config file exists but cannot be read."""
