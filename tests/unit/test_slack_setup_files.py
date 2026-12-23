"""Manifest and env template match the Slack setup spec."""

from pathlib import Path

import yaml

from benedict.doctor import REQUIRED_BOT_SCOPES

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST = REPO_ROOT / "slack-manifest.yaml"
ENV_EXAMPLE = REPO_ROOT / ".env.example"


def test_manifest_lists_required_events_and_scopes():
    data = yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))
    scopes = data["oauth_config"]["scopes"]["bot"]
    events = data["settings"]["event_subscriptions"]["bot_events"]

    assert data["settings"]["socket_mode_enabled"] is True
    assert scopes == list(REQUIRED_BOT_SCOPES)
    assert "app_mentions:read" in scopes
    assert events == ["app_mention", "message.channels", "message.groups"]


def test_env_example_has_empty_required_keys():
    text = ENV_EXAMPLE.read_text(encoding="utf-8")
    assert "SLACK_BOT_TOKEN=\n" in text
    assert "SLACK_APP_TOKEN=\n" in text
    assert "ANTHROPIC_API_KEY=\n" in text
    assert "xoxb-" not in text
    assert "xapp-" not in text
