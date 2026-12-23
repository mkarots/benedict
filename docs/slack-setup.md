Status: Current

# Slack setup and preflight

One-sentence summary:
Create the Slack app from a manifest, copy `.env.example` to `.env`, and run `benedict doctor` so missing tokens, scopes, model access, or repository paths fail in the terminal before the first Slack mention.

## 1. Overview

**What:**
Three setup artifacts: `slack-manifest.yaml`, `.env.example`, and `benedict doctor`.

**Why:**
Install used to walk four Slack pages by hand. Startup only checked that the two Slack tokens were present. A missing scope or a bad Anthropic key showed up after inviting the bot.

**When to use:**
Use this page when creating the Slack app, filling `.env`, or diagnosing a failed `benedict doctor` run. Day-to-day Slack commands stay on [Slack commands](commands.md).

## 2. Non-Goals

Not responsible for:

- A guided `benedict init` wizard, OAuth broker, or hosted Slack manifest URL
- Publishing `benedict-bot` to PyPI
- Changing Slack event handlers or Socket Mode runtime behavior
- Making `gh` or `ntn` required

## 3. Key Concepts & Terminology

| Term | Meaning |
| --- | --- |
| App manifest | `slack-manifest.yaml`. Slack reads it to create the app with Socket Mode, bot events, and bot scopes already set. |
| `.env.example` | Checked-in template with empty `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN`, and `ANTHROPIC_API_KEY`. Copy it to `.env`. |
| `benedict doctor` | Preflight command. Loads `.env`, runs the checks below, prints one line per check, and exits non-zero if any required check fails. |
| Required bot scopes | `chat:write`, `app_mentions:read`, `channels:history`, `channels:read`, `groups:history`, `groups:read` |

## 4. High-Level Design

The developer creates the Slack app from the manifest, copies `.env.example` to `.env`, pastes tokens, then runs `benedict doctor`. Doctor does not start the Slack bot, Operator UI, or Chroma.

Required checks fail the command. Optional `gh` and `ntn` checks print warnings and do not fail the command. Doctor never prints token values or Slack socket URLs.

Invariants:

- Manifest events and scopes match what `src/benedict/slack/app.py` uses.
- `benedict` with no arguments still starts the Slack bot.
- `python -m benedict.main` still starts the Slack bot.

## 5. API / Interface

```bash
cp .env.example .env
benedict doctor
```

`benedict doctor` exit codes:

| Code | Meaning |
| --- | --- |
| 0 | Every required check passed |
| 1 | At least one required check failed |
| 2 | Unknown `benedict` subcommand |

Required checks:

| Check | Pass when |
| --- | --- |
| Environment | `SLACK_BOT_TOKEN`, `SLACK_APP_TOKEN`, and `ANTHROPIC_API_KEY` are set |
| Slack bot token | `auth.test` succeeds |
| Slack scopes | `auth.test` response headers include the six required bot scopes |
| Slack app token | Token starts with `xapp-` and `apps.connections.open` succeeds |
| Anthropic | `models.retrieve` succeeds for `ANTHROPIC_MODEL` (default `claude-sonnet-5-6`) |
| Repositories | Each path in `BENEDICT_REPO_SOURCE_DIRS` (default `~/Projects`) exists and is readable |

Warning checks:

| Check | Warn when |
| --- | --- |
| GitHub CLI | `gh` is missing, or `gh auth status` fails |
| Notion CLI | `ntn` is missing and `NOTION_API_KEY` is unset |

## 6. Happy Path Example

1. At [api.slack.com/apps](https://api.slack.com/apps): **Create New App** → **From an app manifest**. Paste `slack-manifest.yaml`.
2. Create an app-level token with scope `connections:write`. Copy the `xapp-…` token. Install the app and copy the bot token.
3. `cp .env.example .env` and paste the three secrets.
4. Run `benedict doctor`. Every required line is `ok`.
5. Run `make run`, invite the bot, and onboard a repo.

Result: the first Slack mention is a product test. Configuration failures already appeared in the terminal.

## 7. Edge Cases & Failure Modes

| Failure | Doctor result |
| --- | --- |
| `.env` missing and variables unset | Environment check fails and names the missing keys |
| Bot token invalid | Slack bot token check fails with Slack's error |
| App installed before a scope was added | Slack scopes check fails and lists the missing scopes. Reinstall the app. |
| App token is a bot token | Slack app token check fails because the value does not start with `xapp-` |
| Anthropic key rejected or model id unknown | Anthropic check fails with the API error |
| `~/Projects` missing | Repositories check fails and names the path |
| `gh` or `ntn` missing | Warning only |

Doctor does not invite the bot to a channel and does not verify Event Subscriptions beyond the scopes Slack returns on `auth.test`. After changing the manifest, reinstall the app and run doctor again.

## 8. Constraints & Assumptions

- Slack still requires a workspace app. The manifest sets Socket Mode, bot events, and bot scopes. Slack does not create the app-level token from the manifest. After the app exists, create an app-level token with scope `connections:write`.
- `auth.test` reports granted bot scopes. It does not prove the bot was invited to a channel.
- Doctor needs network access to Slack and Anthropic.
- Logs and doctor output must not include token material.

## 9. Alternatives Considered

**Keep the four-page Slack table as the only path.** Rejected. The audit found that path omits events and scopes unless the reader is careful.

**Run the same checks only at `make run`.** Rejected. Startup currently loads Chroma and the Slack socket. Preflight should fail before that.

**Fail doctor when `gh` or `ntn` is missing.** Rejected. Those tools are optional at runtime.

## 10. Open Questions

None for this slice. A guided setup wizard stays out of scope.
