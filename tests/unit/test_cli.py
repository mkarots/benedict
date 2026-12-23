"""benedict CLI dispatches doctor without starting the Slack bot."""

import pytest

from benedict import cli


def test_cli_doctor_uses_run_doctor(monkeypatch):
    monkeypatch.setattr("benedict.doctor.run_doctor", lambda: 1)

    with pytest.raises(SystemExit) as exc:
        cli.main(["doctor"])

    assert exc.value.code == 1


def test_cli_help_lists_doctor(capsys):
    cli.main(["--help"])

    out = capsys.readouterr().out
    assert "benedict doctor" in out


def test_cli_unknown_command_exits_2(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["nope"])

    assert exc.value.code == 2
    assert "Unknown command: nope" in capsys.readouterr().err


def test_cli_no_args_starts_bot(monkeypatch):
    started = {"value": False}

    def fake_main():
        started["value"] = True

    monkeypatch.setattr("benedict.main.main", fake_main)
    cli.main([])
    assert started["value"] is True
