Status: Current

# Install and run

Clone Benedict, install dependencies, set tokens, and start the Slack process.

## Prerequisites

- Python 3.10 or higher
- [uv](https://docs.astral.sh/uv/) (recommended) or pip
- A Slack workspace where you can create apps
- An Anthropic API key for LLM answers (`ANTHROPIC_API_KEY`)
- Optional: [GitHub CLI](https://cli.github.com/) (`gh`)
- Optional: [Notion CLI](https://ntn.dev) (`ntn`) for Slack `run_notion` (`ntn login` or `NOTION_API_KEY`)
- Optional: Cursor or Claude Code, for `benedict-mcp`
- Optional: local git checkouts of the repos you want to onboard

## Package

Benedict is Apache-2.0. `pyproject.toml` also declares authors, classifiers, keywords, and project URLs (Homepage, Repository, Issues) for GitHub and PyPI. Install from this clone. Runtime dependencies are the default install. Development tools (`pytest`, `mypy`, `mkdocs`, `pre-commit`) are the `dev` extra. A PyPI release is not published yet.

## Clone

```bash
git clone https://github.com/mkarots/benedict.git
cd benedict
```

The clone includes `src/benedict/lib` (logging and date helpers used at startup). Git ignores a `/lib/` directory at the repository root only, not that package.

Install uv if needed:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
# or: brew install uv
```

## Install

```bash
make setup
source .venv/bin/activate
make sync
```

Without Make:

```bash
uv venv
source .venv/bin/activate
uv pip install -e .
```

Contributors who need tests, lint, and docs tools should follow `CONTRIBUTING.md` at the repository root and run `make sync-dev`.

## Environment

Create the Slack app at [api.slack.com/apps](https://api.slack.com/apps): **Create New App** → **From an app manifest**. Paste [`slack-manifest.yaml`](https://github.com/mkarots/benedict/blob/main/slack-manifest.yaml). That file turns Socket Mode on and sets the bot events and scopes Benedict uses.

Then:

1. Create an app-level token with scope `connections:write`. Copy it (`xapp-…`). That is `SLACK_APP_TOKEN`. Slack does not create this token from the manifest.
2. **Install App** to the workspace. Copy the Bot User OAuth Token (`xoxb-…`). That is `SLACK_BOT_TOKEN`.
3. Copy the template and paste the three secrets:

```bash
cp .env.example .env
```

`.env` lives in the project directory, or at `BENEDICT_ENV_FILE`. Details: [Slack setup and preflight](slack-setup.md).

If you already created the app by hand, use this table instead of the manifest:

| Page | What to do |
| --- | --- |
| Socket Mode | Turn it on. Create an app-level token with scope `connections:write`. Copy it (`xapp-…`). That is `SLACK_APP_TOKEN`. |
| OAuth & Permissions | Under Bot Token Scopes add `chat:write`, `app_mentions:read`, `channels:history`, `channels:read`, `groups:history`, and `groups:read`. |
| Event Subscriptions | Turn events on. Add the bot events `app_mention`, `message.channels`, and `message.groups`. |
| Install App | Install to the workspace. Copy the Bot User OAuth Token (`xoxb-…`). That is `SLACK_BOT_TOKEN`. |

`app_mention` covers `@benedict` commands and questions, and needs `app_mentions:read`. `message.channels` and `message.groups` deliver thread replies without a mention, progress-question acknowledgments, and background Slack history indexing. `groups:history` and `groups:read` are for private channels.

After you add or change events or scopes, reinstall the app. If Slack asks, invite the bot to the channel again. An existing Slack app created from an older install table needs the same events, scopes, and reinstall.

Benedict uses Socket Mode. You do not need a public webhook URL. If a token leaks, regenerate it in the Slack app.

Every variable: [Configuration](configuration.md).

## Check setup

```bash
benedict doctor
```

Doctor loads `.env`, checks the Slack tokens, bot scopes, Anthropic model access, and repository paths, and prints one line per check. Optional `gh` and `ntn` show as warnings. Fix every `fail` line before starting the bot.

## Run the Slack bot

```bash
make run
```

Or:

```bash
python -m benedict.main
# after install: benedict
```

You should see: `Bot is running! Press Ctrl+C to stop.` and `Operator UI http://127.0.0.1:8765`. After a mention, that page shows the chunks retrieved for the answer. The same process also serves a localhost chat API at `http://127.0.0.1:8766` (`POST /v1/chat`, `GET /health`) for a phone cell or other local client. Set `BENEDICT_CHAT_API=0` to disable it.

Then invite the bot, onboard a repo, and ask. See [Slack commands](commands.md).

## MCP (Cursor / Claude Code)

After a channel is onboarded, the same data can be queried from an IDE without Slack running:

```bash
benedict-mcp
```

Or `make mcp` / `python -m benedict.mcp`. Setup: [MCP](MCP.md). Slack and MCP must share `BENEDICT_DATA_DIR` (default `~/.benedict`).

## Docs UI

```bash
make docs
```

Serves this site at `http://127.0.0.1:8000`. If that port is busy: `DOCS_PORT=8001 make docs`. How the running system is built: [System design](architecture.md).

## Checks

Pull requests and pushes to `main` run lint, type check, and tests. See [Continuous integration](ci.md). After `pre-commit install`, the same Black and Ruff versions run on `git commit`. Contributor setup, tests, and pull request expectations are in `CONTRIBUTING.md` at the repository root.

```bash
make lint
make type-check
make test
```
