"""Preflight checks for Slack tokens, scopes, Anthropic, and repository paths."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, List, Optional, Sequence, TextIO

from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError

from benedict.llm.llm_claude import DEFAULT_ANTHROPIC_MODEL
from benedict.paths import load_runtime_env

REQUIRED_BOT_SCOPES = (
    "chat:write",
    "app_mentions:read",
    "channels:history",
    "channels:read",
    "groups:history",
    "groups:read",
)
REQUIRED_ENV_KEYS = (
    "SLACK_BOT_TOKEN",
    "SLACK_APP_TOKEN",
    "ANTHROPIC_API_KEY",
)


@dataclass(frozen=True)
class CheckResult:
    """One doctor line."""

    name: str
    ok: bool
    detail: str
    warning: bool = False


def _ok(name: str, detail: str) -> CheckResult:
    return CheckResult(name=name, ok=True, detail=detail)


def _fail(name: str, detail: str) -> CheckResult:
    return CheckResult(name=name, ok=False, detail=detail)


def _warn(name: str, detail: str) -> CheckResult:
    return CheckResult(name=name, ok=True, detail=detail, warning=True)


def _oauth_scopes(response: Any) -> set[str]:
    headers = getattr(response, "headers", None) or {}
    raw = headers.get("x-oauth-scopes") or headers.get("X-OAuth-Scopes") or ""
    if isinstance(raw, (list, tuple)):
        raw = ",".join(str(part) for part in raw)
    return {part.strip() for part in str(raw).split(",") if part.strip()}


def _repo_source_dirs() -> List[Path]:
    raw = os.environ.get("BENEDICT_REPO_SOURCE_DIRS", "").strip()
    if not raw:
        return [Path.home() / "Projects"]
    return [Path(part.strip()).expanduser() for part in raw.split(",") if part.strip()]


def check_environment() -> CheckResult:
    missing = [key for key in REQUIRED_ENV_KEYS if not os.environ.get(key)]
    if missing:
        return _fail("environment", "missing " + ", ".join(missing))
    return _ok("environment", "required variables are set")


def check_slack_bot_token(client: Any) -> tuple[CheckResult, Optional[Any]]:
    try:
        response = client.auth_test()
    except SlackApiError as exc:
        error = exc.response.get("error") if exc.response is not None else str(exc)
        return _fail("slack bot token", str(error)), None
    except Exception as exc:
        return _fail("slack bot token", str(exc)), None
    if not response.get("ok"):
        return _fail("slack bot token", str(response.get("error") or "auth.test failed")), None
    user = response.get("user") or response.get("user_id") or "ok"
    return _ok("slack bot token", f"authenticated as {user}"), response


def check_slack_scopes(response: Any) -> CheckResult:
    granted = _oauth_scopes(response)
    missing = [scope for scope in REQUIRED_BOT_SCOPES if scope not in granted]
    if missing:
        return _fail("slack scopes", "missing " + ", ".join(missing) + ". Reinstall the Slack app.")
    return _ok("slack scopes", "required bot scopes are granted")


def check_slack_app_token(app_token: str, client: Any) -> CheckResult:
    if not app_token.startswith("xapp-"):
        return _fail("slack app token", "SLACK_APP_TOKEN must start with xapp-")
    try:
        response = client.apps_connections_open(app_token=app_token)
    except SlackApiError as exc:
        error = exc.response.get("error") if exc.response is not None else str(exc)
        return _fail("slack app token", str(error))
    except Exception as exc:
        return _fail("slack app token", str(exc))
    if not response.get("ok"):
        return _fail(
            "slack app token", str(response.get("error") or "apps.connections.open failed")
        )
    return _ok("slack app token", "Socket Mode connection opened")


def check_anthropic(retrieve_model: Callable[[str], Any], model: str) -> CheckResult:
    try:
        retrieve_model(model)
    except Exception as exc:
        return _fail("anthropic", str(exc))
    return _ok("anthropic", f"model {model} is reachable")


def check_repo_source_dirs(paths: Optional[Sequence[Path]] = None) -> CheckResult:
    dirs = list(paths) if paths is not None else _repo_source_dirs()
    problems: List[str] = []
    for path in dirs:
        if not path.exists():
            problems.append(f"{path} does not exist")
        elif not path.is_dir():
            problems.append(f"{path} is not a directory")
        elif not os.access(path, os.R_OK):
            problems.append(f"{path} is not readable")
    if problems:
        return _fail("repositories", "; ".join(problems))
    shown = ", ".join(str(path) for path in dirs)
    return _ok("repositories", shown)


def check_github_cli(
    which: Callable[[str], Optional[str]] = shutil.which,
    run: Callable[..., Any] = subprocess.run,
) -> CheckResult:
    if not which("gh"):
        return _warn("github cli", "gh is not installed")
    try:
        completed = run(
            ["gh", "auth", "status"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except Exception as exc:
        return _warn("github cli", str(exc))
    if completed.returncode != 0:
        return _warn("github cli", "gh is installed but not authenticated")
    return _ok("github cli", "gh is authenticated")


def check_notion_cli(which: Callable[[str], Optional[str]] = shutil.which) -> CheckResult:
    if os.environ.get("NOTION_API_KEY") or which("ntn"):
        return _ok("notion cli", "Notion access is available")
    return _warn("notion cli", "ntn is not installed and NOTION_API_KEY is unset")


_RESET = "\033[0m"
_STATUS_COLORS = {
    "ok": "\033[32m",
    "warn": "\033[33m",
    "fail": "\033[31m",
}


def color_enabled(stream: Optional[TextIO] = None) -> bool:
    """Use colour when stdout is a terminal and NO_COLOR is unset."""
    if os.environ.get("NO_COLOR"):
        return False
    target = sys.stdout if stream is None else stream
    isatty = getattr(target, "isatty", None)
    return bool(callable(isatty) and isatty())


def _paint(text: str, color: str, enabled: bool) -> str:
    if not enabled:
        return text
    return f"{color}{text}{_RESET}"


def format_result(result: CheckResult, *, color: bool = False) -> str:
    if result.warning:
        status = "warn"
    elif result.ok:
        status = "ok"
    else:
        status = "fail"
    label = _paint(f"{status:4}", _STATUS_COLORS[status], color)
    return f"{label}  {result.name}: {result.detail}"


def run_checks(
    *,
    bot_client: Any = None,
    app_client: Any = None,
    retrieve_model: Optional[Callable[[str], Any]] = None,
    repo_dirs: Optional[Sequence[Path]] = None,
    which: Callable[[str], Optional[str]] = shutil.which,
    run: Callable[..., Any] = subprocess.run,
) -> List[CheckResult]:
    results = [check_environment()]
    bot_token = os.environ.get("SLACK_BOT_TOKEN", "")
    app_token = os.environ.get("SLACK_APP_TOKEN", "")
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    model = os.environ.get("ANTHROPIC_MODEL", DEFAULT_ANTHROPIC_MODEL)

    auth_response = None
    if bot_token:
        client = bot_client if bot_client is not None else WebClient(token=bot_token)
        bot_result, auth_response = check_slack_bot_token(client)
        results.append(bot_result)
        if auth_response is not None:
            results.append(check_slack_scopes(auth_response))
        else:
            results.append(_fail("slack scopes", "skipped because auth.test failed"))
    else:
        results.append(_fail("slack bot token", "SLACK_BOT_TOKEN is not set"))
        results.append(_fail("slack scopes", "skipped because SLACK_BOT_TOKEN is not set"))

    if app_token:
        client = app_client if app_client is not None else WebClient(token=app_token)
        results.append(check_slack_app_token(app_token, client))
    else:
        results.append(_fail("slack app token", "SLACK_APP_TOKEN is not set"))

    if api_key:
        if retrieve_model is None:
            from anthropic import Anthropic

            retrieve_model = Anthropic(api_key=api_key).models.retrieve
        results.append(check_anthropic(retrieve_model, model))
    else:
        results.append(_fail("anthropic", "ANTHROPIC_API_KEY is not set"))

    results.append(check_repo_source_dirs(repo_dirs))
    results.append(check_github_cli(which=which, run=run))
    results.append(check_notion_cli(which=which))
    return results


def doctor_exit_code(results: Iterable[CheckResult]) -> int:
    return 0 if all(result.ok or result.warning for result in results) else 1


def run_doctor() -> int:
    """Load environment, print check lines, and return a process exit code."""
    load_runtime_env()
    results = run_checks()
    use_color = color_enabled()
    for result in results:
        print(format_result(result, color=use_color))
    code = doctor_exit_code(results)
    if code == 0:
        print(_paint("doctor: ready", _STATUS_COLORS["ok"], use_color))
    else:
        print(
            _paint(
                "doctor: fix the failed checks before starting Benedict",
                _STATUS_COLORS["fail"],
                use_color,
            )
        )
    return code
