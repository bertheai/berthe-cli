from __future__ import annotations

import json
from collections.abc import Callable

import httpx
from typer.testing import CliRunner

from berthe_cli.main import app

from .conftest import BASE_URL, LIVE_KEY

LIVE = ["--api-key", LIVE_KEY, "--base-url", BASE_URL]


def completion(text: str = "Mbote!") -> dict[str, object]:
    return {
        "id": "chatcmpl-1",
        "object": "chat.completion",
        "created": 1,
        "model": "berthe-mikro-1.0-instruct",
        "choices": [
            {"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}
        ],
        "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5},
    }


def sse(*parts: str) -> httpx.Response:
    events = [
        {
            "id": "c",
            "model": "m",
            "choices": [{"index": 0, "delta": {"content": p}, "finish_reason": None}],
        }
        for p in parts
    ]
    body = "".join(f"data: {json.dumps(e)}\n\n" for e in events) + "data: [DONE]\n\n"
    return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})


def test_version(runner: CliRunner) -> None:
    result = runner.invoke(app, ["version"])
    assert result.exit_code == 0
    assert result.output.startswith("berthe-cli 0.1.0a1 (berthe SDK ")


def test_help(runner: CliRunner) -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for command in ("chat", "auth", "models", "version"):
        assert command in result.output


def test_models_preview(runner: CliRunner) -> None:
    result = runner.invoke(app, ["models", "list"])
    assert result.exit_code == 0, result.output
    assert "berthe-mikro-1.0-instruct" in result.stdout
    assert "berthe-mikro-1.0-base" in result.stdout
    assert "mode aperçu" in result.stderr


def test_models_live(runner: CliRunner, mock_api: Callable[..., list[httpx.Request]]) -> None:
    seen = mock_api(
        lambda r: httpx.Response(200, json={"data": [{"id": "berthe-x", "owned_by": "fomadev"}]})
    )
    result = runner.invoke(app, ["models", "list", *LIVE])
    assert result.exit_code == 0, result.output
    assert "berthe-x" in result.stdout
    assert "mode aperçu" not in result.output
    assert str(seen[0].url) == f"{BASE_URL}/models"


def test_chat_preview_streams_with_banner(runner: CliRunner) -> None:
    result = runner.invoke(app, ["chat", "Mbote, sango nini?", "--lang", "ln"])
    assert result.exit_code == 0, result.output
    assert result.stdout.startswith("Mbote!")
    assert "mode aperçu" in result.stderr
    assert "mode aperçu" not in result.stdout


def test_chat_preview_no_stream_is_deterministic(runner: CliRunner) -> None:
    first = runner.invoke(app, ["chat", "Habari", "--lang", "sw", "--no-stream"])
    second = runner.invoke(app, ["chat", "Habari", "--lang", "sw", "--no-stream"])
    assert first.exit_code == 0
    assert first.stdout == second.stdout
    assert first.stdout.startswith("Habari!")


def test_chat_reads_stdin(runner: CliRunner) -> None:
    result = runner.invoke(app, ["chat", "-", "--lang", "fr", "--no-stream"], input="Bonjour\n")
    assert result.exit_code == 0
    assert "Bonjour" in result.stdout


def test_chat_live_sends_request(
    runner: CliRunner, mock_api: Callable[..., list[httpx.Request]]
) -> None:
    seen = mock_api(lambda r: httpx.Response(200, json=completion("Mbote na yo!")))
    result = runner.invoke(
        app,
        [
            "chat",
            "Mbote",
            "--lang",
            "ln",
            "--system",
            "Be brief.",
            "--no-stream",
            "--max-tokens",
            "20",
            *LIVE,
        ],
    )
    assert result.exit_code == 0, result.output
    assert result.stdout == "Mbote na yo!\n"
    request = seen[0]
    assert str(request.url) == f"{BASE_URL}/chat/completions"
    assert request.headers["authorization"] == f"Bearer {LIVE_KEY}"
    body = json.loads(request.content)
    assert body["lang"] == "ln"
    assert body["max_tokens"] == 20
    assert body["messages"] == [
        {"role": "system", "content": "Be brief."},
        {"role": "user", "content": "Mbote"},
    ]


def test_chat_live_stream(runner: CliRunner, mock_api: Callable[..., list[httpx.Request]]) -> None:
    mock_api(lambda r: sse("Ha", "bari", "!"))
    result = runner.invoke(app, ["chat", "Habari", *LIVE])
    assert result.exit_code == 0, result.output
    assert result.stdout == "Habari!\n"


def test_chat_auth_error(runner: CliRunner, mock_api: Callable[..., list[httpx.Request]]) -> None:
    mock_api(
        lambda r: httpx.Response(401, json={"error": {"message": "invalid key", "type": "auth"}})
    )
    result = runner.invoke(app, ["chat", "Mbote", "--no-stream", *LIVE])
    assert result.exit_code == 1
    assert "Authentication failed (401)" in result.stderr
    assert "berthe auth login" in result.stderr
    assert LIVE_KEY not in result.output


def test_chat_server_error(runner: CliRunner, mock_api: Callable[..., list[httpx.Request]]) -> None:
    mock_api(lambda r: httpx.Response(400, json={"error": {"message": "bad model"}}))
    result = runner.invoke(app, ["chat", "Mbote", "--no-stream", *LIVE])
    assert result.exit_code == 1
    assert "bad model" in result.stderr


def test_chat_rejects_unknown_language(runner: CliRunner) -> None:
    result = runner.invoke(app, ["chat", "Mbote", "--lang", "xx"])
    assert result.exit_code == 2
    assert "--lang" in result.stderr


def test_chat_rejects_empty_message(runner: CliRunner) -> None:
    result = runner.invoke(app, ["chat", "-"], input="   \n")
    assert result.exit_code == 2


def test_interactive_chat_keeps_history(
    runner: CliRunner, mock_api: Callable[..., list[httpx.Request]]
) -> None:
    replies = iter(["Mbote!", "Malamu."])
    seen = mock_api(lambda r: httpx.Response(200, json=completion(next(replies))))
    result = runner.invoke(
        app, ["chat", "--no-stream", *LIVE], input="Mbote\nSango?\n/exit\nignored\n"
    )
    assert result.exit_code == 0, result.output
    assert result.stdout.splitlines()[-2:] == ["Mbote!", "Malamu."]
    assert len(seen) == 2
    second = json.loads(seen[1].content)["messages"]
    assert [m["content"] for m in second] == ["Mbote", "Mbote!", "Sango?"]


def test_interactive_reset(runner: CliRunner, mock_api: Callable[..., list[httpx.Request]]) -> None:
    seen = mock_api(lambda r: httpx.Response(200, json=completion()))
    runner.invoke(app, ["chat", "--no-stream", *LIVE], input="one\n/reset\ntwo\n")
    assert [m["content"] for m in json.loads(seen[1].content)["messages"]] == ["two"]


def test_utf8_output(runner: CliRunner, mock_api: Callable[..., list[httpx.Request]]) -> None:
    mock_api(lambda r: httpx.Response(200, json=completion("Nalingi yɔ̌ mingi, ɛɛ!")))
    result = runner.invoke(app, ["chat", "Mbote", "--no-stream", *LIVE])
    assert result.exit_code == 0, result.output
    assert result.stdout == "Nalingi yɔ̌ mingi, ɛɛ!\n"
