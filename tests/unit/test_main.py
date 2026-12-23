"""Startup token checks must not write Slack token material to logs."""

import logging

import pytest

from benedict.main import require_slack_tokens

BOT_TOKEN = "xoxb-test-bot-token-value-do-not-log"
APP_TOKEN = "xapp-test-app-token-value-do-not-log"


def test_require_slack_tokens_returns_env_values(monkeypatch):
    monkeypatch.setenv("SLACK_BOT_TOKEN", BOT_TOKEN)
    monkeypatch.setenv("SLACK_APP_TOKEN", APP_TOKEN)

    bot_token, app_token = require_slack_tokens()

    assert bot_token == BOT_TOKEN
    assert app_token == APP_TOKEN


def test_require_slack_tokens_logs_presence_without_token_material(monkeypatch, caplog):
    monkeypatch.setenv("SLACK_BOT_TOKEN", BOT_TOKEN)
    monkeypatch.setenv("SLACK_APP_TOKEN", APP_TOKEN)

    with caplog.at_level(logging.INFO, logger="benedict.main"):
        require_slack_tokens()

    log_text = caplog.text
    assert "SLACK_BOT_TOKEN is set" in log_text
    assert "SLACK_APP_TOKEN is set" in log_text
    assert BOT_TOKEN not in log_text
    assert APP_TOKEN not in log_text
    assert BOT_TOKEN[:20] not in log_text
    assert APP_TOKEN[:20] not in log_text


def test_require_slack_tokens_missing_bot_token(monkeypatch):
    monkeypatch.delenv("SLACK_BOT_TOKEN", raising=False)
    monkeypatch.setenv("SLACK_APP_TOKEN", APP_TOKEN)

    with pytest.raises(ValueError, match="Missing SLACK_BOT_TOKEN"):
        require_slack_tokens()


def test_require_slack_tokens_missing_app_token(monkeypatch):
    monkeypatch.setenv("SLACK_BOT_TOKEN", BOT_TOKEN)
    monkeypatch.delenv("SLACK_APP_TOKEN", raising=False)

    with pytest.raises(ValueError, match="Missing SLACK_APP_TOKEN"):
        require_slack_tokens()
