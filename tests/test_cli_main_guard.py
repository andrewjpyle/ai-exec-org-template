import runpy
import sys

import pytest


def test_running_the_cli_module_as_a_script_exits_with_main_return_code(monkeypatch, capsys):
    # no subcommand: main() prints help and returns 2, and the __main__ guard must pass that to sys.exit
    monkeypatch.setattr(sys, "argv", ["exec-org"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("exec_org.cli", run_name="__main__")
    assert exc.value.code == 2
    assert "usage: exec-org" in capsys.readouterr().out


def test_running_the_cli_module_as_a_script_exits_zero_on_success(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["exec-org", "--version"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("exec_org.cli", run_name="__main__")
    assert exc.value.code == 0
    assert "exec-org" in capsys.readouterr().out
