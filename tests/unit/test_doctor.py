"""benedict doctor checks setup without starting the Slack bot."""

from pathlib import Path
from types import SimpleNamespace

from slack_sdk.errors import SlackApiError

from benedict.doctor import (
    REQUIRED_BOT_SCOPES,
    CheckResult,
    check_anthropic,
    check_environment,
    check_repo_source_dirs,
    check_slack_app_token,
    check_slack_bot_token,
    check_slack_scopes,
    color_enabled,
    doctor_exit_code,
    format_result,
    run_checks,
    run_doctor,
)


class FakeResponse(dict):
    def __init__(self, data, headers=None):
        super().__init__(data)
        self.headers = headers or {}


class FakeClient:
    def __init__(self, auth=None, connections=None, auth_error=None, connections_error=None):
        self._auth = auth
        self._connections = connections
        self._auth_error = auth_error
        self._connections_error = connections_error

    def auth_test(self):
        if self._auth_error:
            raise self._auth_error
        return self._auth

    def apps_connections_open(self, *, app_token: str):
        self.opened_app_token = app_token
        if self._connections_error:
            raise self._connections_error
        return self._connections


def test_check_environment_lists_missing_keys(monkeypatch):
    monkeypatch.delenv("SLACK_BOT_TOKEN", raising=False)
    monkeypatch.delenv("SLACK_APP_TOKEN", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    result = check_environment()

    assert result.ok is False
    assert "SLACK_BOT_TOKEN" in result.detail
    assert "ANTHROPIC_API_KEY" in result.detail


def test_check_slack_bot_token_success():
    client = FakeClient(auth=FakeResponse({"ok": True, "user": "benedict"}))

    result, response = check_slack_bot_token(client)

    assert result.ok is True
    assert "benedict" in result.detail
    assert response is not None


def test_check_environment_passes_when_required_keys_are_set(monkeypatch):
    monkeypatch.setenv("SLACK_BOT_TOKEN", "xoxb-test")
    monkeypatch.setenv("SLACK_APP_TOKEN", "xapp-test")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")

    result = check_environment()

    assert result.ok is True


def test_check_slack_bot_token_failure():
    client = FakeClient(auth_error=RuntimeError("invalid_auth"))

    result, response = check_slack_bot_token(client)

    assert result.ok is False
    assert "invalid_auth" in result.detail
    assert response is None


def test_check_slack_bot_token_uses_slack_api_error():
    client = FakeClient(
        auth_error=SlackApiError(
            "invalid_auth", FakeResponse({"ok": False, "error": "invalid_auth"})
        )
    )

    result, response = check_slack_bot_token(client)

    assert result.ok is False
    assert result.detail == "invalid_auth"
    assert response is None


def test_check_slack_bot_token_not_ok_response():
    client = FakeClient(auth=FakeResponse({"ok": False, "error": "not_authed"}))

    result, response = check_slack_bot_token(client)

    assert result.ok is False
    assert "not_authed" in result.detail
    assert response is None


def test_check_slack_scopes_reports_missing_private_channel_scopes():
    response = FakeResponse(
        {"ok": True},
        headers={"x-oauth-scopes": "chat:write,channels:history,channels:read"},
    )

    result = check_slack_scopes(response)

    assert result.ok is False
    assert "app_mentions:read" in result.detail
    assert "groups:history" in result.detail
    assert "groups:read" in result.detail


def test_check_slack_scopes_accepts_required_scopes():
    response = FakeResponse(
        {"ok": True},
        headers={"x-oauth-scopes": ",".join(REQUIRED_BOT_SCOPES)},
    )

    result = check_slack_scopes(response)

    assert result.ok is True


def test_check_slack_scopes_reads_header_list():
    response = FakeResponse({"ok": True}, headers={"X-OAuth-Scopes": list(REQUIRED_BOT_SCOPES)})

    result = check_slack_scopes(response)

    assert result.ok is True


def test_check_slack_app_token_rejects_bot_token():
    result = check_slack_app_token("xoxb-not-an-app-token", FakeClient())

    assert result.ok is False
    assert "xapp-" in result.detail


def test_check_slack_app_token_opens_socket_mode():
    client = FakeClient(connections=FakeResponse({"ok": True, "url": "wss://example"}))

    result = check_slack_app_token("xapp-test-token", client)

    assert result.ok is True
    assert client.opened_app_token == "xapp-test-token"
    assert "wss://" not in result.detail


def test_check_slack_app_token_reports_connection_error():
    client = FakeClient(connections_error=RuntimeError("invalid_auth"))

    result = check_slack_app_token("xapp-test-token", client)

    assert result.ok is False
    assert "invalid_auth" in result.detail


def test_check_slack_app_token_not_ok_response():
    client = FakeClient(connections=FakeResponse({"ok": False, "error": "not_allowed_token_type"}))

    result = check_slack_app_token("xapp-test-token", client)

    assert result.ok is False
    assert "not_allowed_token_type" in result.detail


def test_check_anthropic_reports_api_error():
    def retrieve(_model: str):
        raise RuntimeError("invalid x-api-key")

    result = check_anthropic(retrieve, "claude-sonnet-5-6")

    assert result.ok is False
    assert "invalid x-api-key" in result.detail


def test_check_anthropic_success():
    result = check_anthropic(
        lambda _model: SimpleNamespace(id="claude-sonnet-5-6"), "claude-sonnet-5-6"
    )

    assert result.ok is True
    assert "claude-sonnet-5-6" in result.detail


def test_check_repo_source_dirs_requires_readable_directory(tmp_path: Path):
    missing = tmp_path / "missing"

    result = check_repo_source_dirs([missing])

    assert result.ok is False
    assert str(missing) in result.detail


def test_check_repo_source_dirs_rejects_file(tmp_path: Path):
    target = tmp_path / "not-a-dir"
    target.write_text("x", encoding="utf-8")

    result = check_repo_source_dirs([target])

    assert result.ok is False
    assert "not a directory" in result.detail


def test_check_repo_source_dirs_reads_env(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("BENEDICT_REPO_SOURCE_DIRS", str(tmp_path))

    result = check_repo_source_dirs()

    assert result.ok is True
    assert str(tmp_path) in result.detail


def test_run_checks_warnings_do_not_fail(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("SLACK_BOT_TOKEN", "xoxb-test")
    monkeypatch.setenv("SLACK_APP_TOKEN", "xapp-test")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    monkeypatch.delenv("NOTION_API_KEY", raising=False)
    scopes = ",".join(REQUIRED_BOT_SCOPES)
    bot = FakeClient(
        auth=FakeResponse({"ok": True, "user": "benedict"}, {"x-oauth-scopes": scopes})
    )
    app = FakeClient(connections=FakeResponse({"ok": True}))

    results = run_checks(
        bot_client=bot,
        app_client=app,
        retrieve_model=lambda _model: SimpleNamespace(id="claude-sonnet-5-6"),
        repo_dirs=[tmp_path],
        which=lambda _name: None,
    )

    assert doctor_exit_code(results) == 0
    warnings = [result.name for result in results if result.warning]
    assert "github cli" in warnings
    assert "notion cli" in warnings


def test_run_checks_fail_when_scopes_missing(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("SLACK_BOT_TOKEN", "xoxb-test")
    monkeypatch.setenv("SLACK_APP_TOKEN", "xapp-test")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    bot = FakeClient(
        auth=FakeResponse(
            {"ok": True, "user": "benedict"},
            {"x-oauth-scopes": "chat:write,channels:history,channels:read"},
        )
    )
    app = FakeClient(connections=FakeResponse({"ok": True}))

    results = run_checks(
        bot_client=bot,
        app_client=app,
        retrieve_model=lambda _model: None,
        repo_dirs=[tmp_path],
        which=lambda name: "/usr/bin/" + name,
        run=lambda *args, **kwargs: SimpleNamespace(returncode=0),
    )

    assert doctor_exit_code(results) == 1
    scopes = next(result for result in results if result.name == "slack scopes")
    assert scopes.ok is False


def test_run_checks_fails_when_tokens_missing(monkeypatch, tmp_path: Path):
    monkeypatch.delenv("SLACK_BOT_TOKEN", raising=False)
    monkeypatch.delenv("SLACK_APP_TOKEN", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    results = run_checks(repo_dirs=[tmp_path], which=lambda _name: None)

    assert doctor_exit_code(results) == 1
    names = {result.name: result for result in results}
    assert names["slack bot token"].ok is False
    assert names["slack app token"].ok is False
    assert names["anthropic"].ok is False


def test_github_cli_warns_when_unauthenticated():
    from benedict.doctor import check_github_cli

    result = check_github_cli(
        which=lambda _name: "/usr/bin/gh",
        run=lambda *args, **kwargs: SimpleNamespace(returncode=1),
    )

    assert result.warning is True
    assert result.ok is True


def test_format_result_never_needs_token_values():
    line = format_result(
        CheckResult(name="environment", ok=True, detail="required variables are set")
    )
    assert line.startswith("ok")
    assert "xoxb-" not in line
    assert "\033[" not in line


def test_format_result_colors_status_labels():
    ok = format_result(CheckResult(name="environment", ok=True, detail="set"), color=True)
    warn = format_result(
        CheckResult(name="github cli", ok=True, detail="missing", warning=True),
        color=True,
    )
    fail = format_result(CheckResult(name="anthropic", ok=False, detail="bad key"), color=True)

    assert "\033[32mok" in ok
    assert "\033[33mwarn" in warn
    assert "\033[31mfail" in fail
    assert ok.endswith("environment: set")


def test_color_enabled_respects_no_color_and_tty(monkeypatch):
    class Tty:
        def isatty(self):
            return True

    class Pipe:
        def isatty(self):
            return False

    monkeypatch.delenv("NO_COLOR", raising=False)
    assert color_enabled(Tty()) is True
    assert color_enabled(Pipe()) is False

    monkeypatch.setenv("NO_COLOR", "1")
    assert color_enabled(Tty()) is False


def test_run_doctor_prints_checks_without_token_values(monkeypatch, capsys, tmp_path):
    bot_token = "xoxb-test-bot-token-value-do-not-print"
    app_token = "xapp-test-app-token-value-do-not-print"
    monkeypatch.setenv("SLACK_BOT_TOKEN", bot_token)
    monkeypatch.setenv("SLACK_APP_TOKEN", app_token)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-do-not-print")
    monkeypatch.setattr("benedict.doctor.load_runtime_env", lambda: tmp_path / ".env")
    monkeypatch.setattr(
        "benedict.doctor.run_checks",
        lambda: [
            CheckResult(name="environment", ok=True, detail="required variables are set"),
            CheckResult(name="slack bot token", ok=True, detail="authenticated as benedict"),
            CheckResult(name="slack scopes", ok=True, detail="required bot scopes are granted"),
            CheckResult(name="slack app token", ok=True, detail="Socket Mode connection opened"),
            CheckResult(name="anthropic", ok=True, detail="model claude-sonnet-5-6 is reachable"),
            CheckResult(name="repositories", ok=True, detail=str(tmp_path)),
        ],
    )

    assert run_doctor() == 0
    out = capsys.readouterr().out
    assert "doctor: ready" in out
    assert bot_token not in out
    assert app_token not in out
    assert "sk-test-do-not-print" not in out
    assert "wss://" not in out


def test_run_doctor_prints_fix_message_on_failure(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr("benedict.doctor.load_runtime_env", lambda: tmp_path / ".env")
    monkeypatch.setattr(
        "benedict.doctor.run_checks",
        lambda: [CheckResult(name="environment", ok=False, detail="missing SLACK_BOT_TOKEN")],
    )

    assert run_doctor() == 1
    out = capsys.readouterr().out
    assert "fail" in out
    assert "doctor: fix the failed checks before starting Benedict" in out
