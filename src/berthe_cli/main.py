"""The ``berthe`` command."""

from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import Enum
from typing import Annotated

import typer
from berthe import LANGUAGES, AuthError, Berthe, BertheError, Message, RateLimitError
from berthe import __version__ as sdk_version
from rich.console import Console
from rich.table import Table

from . import _client, config
from ._version import __version__

PREVIEW_KEY_PREFIX = "sk-berthe-preview-"
LIVE_KEY_PREFIX = "sk-berthe-live-"

app = typer.Typer(
    name="berthe",
    help="Chat with Berthe in Lingala, Swahili, Kikongo, Tshiluba, French and English.",
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode="rich",
)
auth_app = typer.Typer(help="Store, check or remove your API key.", no_args_is_help=True)
models_app = typer.Typer(help="List available models.", no_args_is_help=True)
app.add_typer(auth_app, name="auth")
app.add_typer(models_app, name="models")


def _ensure_utf8() -> None:
    """On Windows, pipes and files default to the ANSI code page, which cannot encode
    Lingala's ɛ and ɔ. Switch non-console streams to UTF-8."""
    if sys.platform != "win32":
        return
    for stream in (sys.stdout, sys.stderr):
        encoding = (getattr(stream, "encoding", None) or "").lower().replace("-", "")
        reconfigure = getattr(stream, "reconfigure", None)
        if encoding != "utf8" and reconfigure is not None and not stream.isatty():
            reconfigure(encoding="utf-8", errors="replace")


@app.callback()
def _root() -> None:
    _ensure_utf8()


class ModeChoice(str, Enum):
    auto = "auto"
    preview = "preview"
    live = "live"


def _err() -> Console:
    return Console(stderr=True, highlight=False)


def _out() -> Console:
    return Console(highlight=False)


def _banner(client: Berthe) -> None:
    if client.is_preview:
        _err().print(
            "[yellow]Preview mode (mode aperçu):[/] simulated offline answers. "
            "Run [bold]berthe auth login[/] or set BERTHE_API_URL and BERTHE_API_KEY"
            " to use the API.",
        )


@contextmanager
def _handle_errors() -> Iterator[None]:
    try:
        yield
    except config.ConfigError as exc:
        _err().print(f"[red]Error:[/] {exc}", markup=True)
        raise typer.Exit(2) from exc
    except AuthError as exc:
        _err().print(f"[red]Authentication failed ({exc.status_code}):[/] {exc.message}")
        _err().print(
            "Check your key with [bold]berthe auth status[/] or run [bold]berthe auth login[/]."
        )
        raise typer.Exit(1) from exc
    except RateLimitError as exc:
        wait = f" Retry in {exc.retry_after:.0f} s." if exc.retry_after else ""
        _err().print(f"[red]Rate limited:[/] {exc.message}.{wait}")
        raise typer.Exit(1) from exc
    except BertheError as exc:
        status = f" ({exc.status_code})" if exc.status_code else ""
        _err().print(f"[red]Error{status}:[/] {exc.message}")
        raise typer.Exit(1) from exc
    except ValueError as exc:  # invalid arguments, caught before any request
        _err().print(f"[red]Invalid argument:[/] {exc}")
        raise typer.Exit(2) from exc


def _client_from(
    api_key: str | None, base_url: str | None, mode: ModeChoice, timeout: float = 30.0
) -> Berthe:
    settings = config.resolve(api_key=api_key, base_url=base_url)
    return _client.make_client(settings, mode=mode.value, timeout=timeout)


ApiKeyOpt = Annotated[
    str | None,
    typer.Option(
        "--api-key",
        help="API key (default: $BERTHE_API_KEY or the config file).",
        show_default=False,
    ),
]
BaseUrlOpt = Annotated[
    str | None,
    typer.Option(
        "--base-url",
        help="API URL with /v1 (default: $BERTHE_API_URL or the config file).",
        show_default=False,
    ),
]
ModeOpt = Annotated[
    ModeChoice,
    typer.Option(
        "--mode",
        help="auto: live when a URL and a live key are set; preview: offline;"
        " live: always call the API.",
    ),
]


@app.command()
def version() -> None:
    """Show the CLI and SDK versions."""
    _out().print(f"berthe-cli {__version__} (berthe SDK {sdk_version})")


# --------------------------------------------------------------------------- auth


@auth_app.command("login")
def auth_login(
    api_key: Annotated[
        str | None,
        typer.Option(
            "--api-key", help="Your key. Prompted (hidden) when omitted.", show_default=False
        ),
    ] = None,
    base_url: Annotated[
        str | None,
        typer.Option("--base-url", help="API URL, including /v1.", show_default=False),
    ] = None,
) -> None:
    """Save a key (and optionally the API URL) to ~/.berthe/config.toml."""
    with _handle_errors():
        if not api_key:
            api_key = typer.prompt("API key", hide_input=True).strip()
        if not api_key:
            _err().print("[red]No key given.[/]")
            raise typer.Exit(2)
        if any(c.isspace() for c in api_key):
            _err().print("[red]The key contains whitespace; check that you pasted it whole.[/]")
            raise typer.Exit(2)
        if api_key.startswith(PREVIEW_KEY_PREFIX):
            _err().print(
                "[yellow]Note:[/] preview keys never reach the API;"
                " the CLI will stay in preview mode."
            )
        elif not api_key.startswith(LIVE_KEY_PREFIX):
            _err().print(f"[yellow]Note:[/] Berthe keys usually start with {LIVE_KEY_PREFIX}")
        values = config.read_file()
        values["api_key"] = api_key
        if base_url:
            values["base_url"] = base_url.rstrip("/")
        path = config.write_file(values)
        _out().print(f"Saved key {_client.mask(api_key)} to {path}")
        if not values.get("base_url") and not config.resolve().base_url:
            _out().print(
                "No API URL set yet: pass --base-url or set BERTHE_API_URL to leave preview mode."
            )


@auth_app.command("logout")
def auth_logout() -> None:
    """Delete the saved config file."""
    with _handle_errors():
        path = config.config_path()
        if config.delete_file():
            _out().print(f"Removed {path}")
        else:
            _out().print("Nothing to remove: no saved key.")


@auth_app.command("status")
def auth_status(api_key: ApiKeyOpt = None, base_url: BaseUrlOpt = None) -> None:
    """Show which key and URL the CLI would use, and the resulting mode."""
    with _handle_errors():
        settings = config.resolve(api_key=api_key, base_url=base_url)
        client = _client.make_client(settings)
        out = _out()
        out.print(f"Mode:    {client.mode}")
        out.print(f"API URL: {settings.base_url or '(none)'}  [dim]({settings.base_url_source})[/]")
        out.print(f"API key: {_client.mask(settings.api_key)}  [dim]({settings.api_key_source})[/]")


# --------------------------------------------------------------------------- models


@models_app.command("list")
def models_list(
    api_key: ApiKeyOpt = None, base_url: BaseUrlOpt = None, mode: ModeOpt = ModeChoice.auto
) -> None:
    """List the models available to your key."""
    with _handle_errors():
        client = _client_from(api_key, base_url, mode)
        _banner(client)
        table = Table("ID", "Owner", show_edge=False, header_style="bold")
        for model in client.models():
            table.add_row(model.id, model.owned_by or "")
        _out().print(table)


# --------------------------------------------------------------------------- chat


def _read_prompt(prompt: str | None) -> str | None:
    if prompt == "-":
        return sys.stdin.read().strip()
    return prompt


@dataclass(frozen=True)
class _ChatOptions:
    model: str
    lang: str | None
    temperature: float | None
    max_tokens: int | None


def _answer(client: Berthe, messages: list[Message], stream: bool, opts: _ChatOptions) -> str:
    if not stream:
        response = client.chat(
            messages=messages,
            model=opts.model,
            lang=opts.lang,
            temperature=opts.temperature,
            max_tokens=opts.max_tokens,
        )
        sys.stdout.write(response.text + "\n")
        sys.stdout.flush()
        return response.text
    parts: list[str] = []
    with client.chat(
        messages=messages,
        stream=True,
        model=opts.model,
        lang=opts.lang,
        temperature=opts.temperature,
        max_tokens=opts.max_tokens,
    ) as chunks:
        for chunk in chunks:
            if chunk.delta:
                parts.append(chunk.delta)
                sys.stdout.write(chunk.delta)
                sys.stdout.flush()
    sys.stdout.write("\n")
    sys.stdout.flush()
    return "".join(parts)


@app.command()
def chat(
    prompt: Annotated[
        str | None,
        typer.Argument(
            help="Your message. Use - to read it from stdin; omit it for an interactive chat.",
            show_default=False,
        ),
    ] = None,
    model: Annotated[
        str, typer.Option("--model", "-m", help="Model ID.")
    ] = "berthe-mikro-1.0-instruct",
    lang: Annotated[
        str | None,
        typer.Option(
            "--lang", "-l", help=f"Answer language: {', '.join(LANGUAGES)}.", show_default=False
        ),
    ] = None,
    system: Annotated[
        str | None, typer.Option("--system", "-s", help="System prompt.", show_default=False)
    ] = None,
    stream: Annotated[
        bool, typer.Option("--stream/--no-stream", help="Print the answer as it arrives.")
    ] = True,
    temperature: Annotated[float | None, typer.Option(help="0 to 2.", show_default=False)] = None,
    max_tokens: Annotated[
        int | None, typer.Option(help="Maximum tokens to generate.", show_default=False)
    ] = None,
    timeout: Annotated[float, typer.Option(help="Request timeout in seconds.")] = 30.0,
    api_key: ApiKeyOpt = None,
    base_url: BaseUrlOpt = None,
    mode: ModeOpt = ModeChoice.auto,
) -> None:
    """Send a message, or start an interactive chat when no message is given."""
    with _handle_errors():
        if lang is not None and lang not in LANGUAGES:
            raise ValueError(f"--lang must be one of {', '.join(LANGUAGES)}, got {lang!r}")
        client = _client_from(api_key, base_url, mode, timeout)
        _banner(client)
        options = _ChatOptions(model, lang, temperature, max_tokens)
        history: list[Message] = [{"role": "system", "content": system}] if system else []

        text = _read_prompt(prompt)
        if text is not None:
            if not text:
                raise ValueError("the message is empty")
            history.append({"role": "user", "content": text})
            _answer(client, history, stream, options)
            return

        if not sys.stdin.isatty():
            _err().print("[dim]Reading messages from stdin, one per line.[/]")
        else:
            _err().print(
                "[dim]Interactive chat. Type /exit or press Ctrl+D to quit, /reset to clear.[/]"
            )
        while True:
            try:
                line = input("> " if sys.stdin.isatty() else "")
            except (EOFError, KeyboardInterrupt):
                break
            line = line.strip()
            if not line:
                continue
            if line in {"/exit", "/quit"}:
                break
            if line == "/reset":
                history = history[:1] if system else []
                _err().print("[dim]History cleared.[/]")
                continue
            history.append({"role": "user", "content": line})
            reply = _answer(client, history, stream, options)
            history.append({"role": "assistant", "content": reply})


if __name__ == "__main__":  # pragma: no cover
    app()
