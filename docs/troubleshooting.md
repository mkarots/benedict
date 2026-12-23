Status: Current

# Troubleshooting

**`ModuleNotFoundError: No module named 'benedict.lib'`.** You cloned before those files were tracked. Pull the latest `main` and confirm `src/benedict/lib/logging.py` exists.

**Bot does not respond.** Confirm the process is running, the bot is in the channel, and you @mentioned it (or replied in a thread Benedict already joined). Check the terminal log. Event Subscriptions must include `app_mention`, and Bot Token Scopes must include `app_mentions:read`. Thread replies without a mention also need `message.channels` in public channels and `message.groups` in private channels.

**Missing `SLACK_BOT_TOKEN` or `SLACK_APP_TOKEN`.** Copy `.env.example` to `.env` in the project directory (or set `BENEDICT_ENV_FILE`). Names must match, with no spaces around `=`. Restart after you edit. Tokens come from [Install and run](install.md). Run `benedict doctor` to name the missing keys.

**`benedict doctor` reports a failed check.** Read the `fail` line. A missing scope means reinstall the Slack app after the manifest or the fallback table in [Install and run](install.md). An Anthropic failure is the API error for `ANTHROPIC_API_KEY` or `ANTHROPIC_MODEL`. Warnings for `gh` or `ntn` do not block startup.

**Bot cannot read channel history.** Add `channels:history` under Bot Token Scopes. In private channels also add `groups:history` and `groups:read`. Reinstall the app, and invite the bot to the channel. `benedict doctor` lists missing bot scopes from Slack.

**Channel is not onboarded.** Run `@benedict onboard repo org/repo` against a directory that exists locally.

**Repository not found.** Set `BENEDICT_REPO_SOURCE_DIRS` to the parent of your checkouts, or pass an absolute path in the onboard command. See [Slack commands](commands.md).

**LLM answers are stubs.** Set `ANTHROPIC_API_KEY`. Without it, Benedict acknowledges the repo but does not call Claude.

**GitHub tool fails.** Install `gh` on the host and run `gh auth login`. Benedict does not ship a GitHub token of its own.

**Notion tool fails.** Install `ntn` on the host (`curl -fsSL https://ntn.dev | bash`) and run `ntn login`, or set `NOTION_API_KEY`. Then `@benedict link notion https://www.notion.so/your-page-or-database`.

**Corrupt state.** Stop the bot, delete `~/.benedict/state.json`, restart, and re-onboard channels. Conversations in that file are lost.

**Wrong or empty Slack reply.** Open the operator console at `http://127.0.0.1:8765` and inspect the run. **Chunks retrieved** is what Chroma returned; **Files stuffed into prompt** is what Claude actually saw. Request routing: `artifacts/REQUEST_PATH.html`.

All variables: [Configuration](configuration.md).
