# berthe-cli

Command-line interface for the **Berthe API**: chat with Berthe-Mikro in Lingala, Swahili,
Kikongo, Tshiluba, French and English from your terminal. Built on the
[berthe Python SDK](https://github.com/bertheai/berthe-python).

[![CI](https://github.com/bertheai/berthe-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/bertheai/berthe-cli/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

> **Status: alpha (`0.1.0a1`), not yet published on PyPI.** The public API is not online yet,
> so the CLI runs in **preview mode** (mode aperçu) by default: answers are simulated locally,
> deterministic, and a yellow banner on stderr says so. Nothing is sent over the network.

Full documentation: [berthe-docs](https://github.com/bertheai/berthe-docs).

## Install

From GitHub until the first PyPI release:

```bash
pipx install git+https://github.com/bertheai/berthe-cli.git
# or
pip install git+https://github.com/bertheai/berthe-cli.git
```

After the release: `pipx install berthe-cli`. The command is `berthe`.

## Usage

```bash
berthe chat "Mbote! Olobaka minoko nini?" --lang ln
berthe chat "Habari, eleza Mto Kongo" --lang sw --no-stream
echo "Bonjour Berthe" | berthe chat - --lang fr
berthe chat --system "Answer in one sentence."    # interactive: /reset, /exit, Ctrl+D
berthe models list
berthe version
```

| Command                   | What it does                                                         |
|---------------------------|----------------------------------------------------------------------|
| `berthe chat [MESSAGE]`   | One answer, or an interactive chat without `MESSAGE` (`-` reads stdin) |
| `berthe models list`      | Models available to your key                                         |
| `berthe auth login`       | Save your key (hidden prompt) and optionally `--base-url`            |
| `berthe auth status`      | Show the mode, the URL and the masked key, and where each comes from |
| `berthe auth logout`      | Delete the saved config file                                         |
| `berthe version`          | CLI and SDK versions                                                 |

`chat` options: `--model/-m`, `--lang/-l` (`ln`, `sw`, `kg`, `lu`, `fr`, `en`), `--system/-s`,
`--stream/--no-stream` (streams by default), `--temperature`, `--max-tokens`, `--timeout`.
Every API command also takes `--api-key`, `--base-url` and `--mode auto|preview|live`.

The answer goes to stdout; the banner and errors go to stderr, so `berthe chat … > answer.txt`
keeps only the answer. Exit codes: `0` success, `1` API error, `2` invalid argument or config.

## Configuration

Values are looked up in this order: command-line options, then environment variables, then
the config file.

| Setting | Option       | Environment variable | Config file key |
|---------|--------------|----------------------|-----------------|
| API key | `--api-key`  | `BERTHE_API_KEY`     | `api_key`       |
| API URL | `--base-url` | `BERTHE_API_URL`     | `base_url`      |

`berthe auth login` writes `~/.berthe/config.toml` (or `$BERTHE_CONFIG_DIR/config.toml`).
On Linux and macOS the file is created with mode `0600` and its folder with `0700`. On
Windows it inherits the permissions of your user profile. The key is never printed: the CLI
only shows a masked form such as `sk-berthe-live-…a1b2`. Never commit the file or a `.env`.

**Modes.** `auto` (default) calls the API only when a URL **and** a key that does not start
with `sk-berthe-preview-` are set; otherwise it stays in preview mode. `--mode preview` always
stays offline; `--mode live` always calls the URL, with or without a key (useful for a local
OpenAI-compatible server).

## Languages

| Code | Language                                                            |
|------|---------------------------------------------------------------------|
| `ln` | Lingala                                                             |
| `sw` | Swahili                                                             |
| `kg` | Kikongo, as spoken in Kinshasa, Kongo Central and Bandundu (Kituba) |
| `lu` | Tshiluba                                                            |
| `fr` | French                                                              |
| `en` | English                                                             |

## Development

```bash
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
ruff check . && ruff format --check .
mypy
pytest       # no network, never touches your real ~/.berthe
```

## License

[MIT](LICENSE) © FomaDev. The Berthe-Mikro model itself is developed in
[fomadev/berthe](https://github.com/fomadev/berthe) under its own licence.

---

## Résumé en français

`berthe-cli` fournit la commande `berthe` pour discuter avec Berthe dans le terminal, en
lingala, swahili, kikongo, tshiluba, français et anglais :
`berthe chat "Mbote" --lang ln`. Tant que l'API publique n'est pas en ligne, la CLI fonctionne
en **mode aperçu** : réponses simulées localement, signalées par un bandeau jaune, sans aucun
appel réseau. `berthe auth login` enregistre votre clé dans `~/.berthe/config.toml` (droits
`0600`), et elle n'est jamais affichée en clair. Les variables `BERTHE_API_URL` et
`BERTHE_API_KEY` sont prises en compte. Documentation complète :
[berthe-docs](https://github.com/bertheai/berthe-docs).
