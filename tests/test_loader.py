"""Roster loader: path order, and a clear error when a roles file cannot be imported."""

import pytest

from exec_org.loader import load_roles


def test_unimportable_path_raises_import_error(tmp_path):
    # A file with no .py suffix gives importlib no loader, so the guard must raise.
    bad = tmp_path / "roles.txt"
    bad.write_text("x = 1\n")
    with pytest.raises(ImportError, match="cannot load roles from"):
        load_roles(str(bad))


def test_import_error_names_the_path(tmp_path):
    bad = tmp_path / "roles.unknown"
    bad.write_text("")
    with pytest.raises(ImportError) as exc:
        load_roles(str(bad))
    assert str(bad) in str(exc.value)


def test_explicit_path_loads_that_module(tmp_path):
    f = tmp_path / "mine.py"
    f.write_text("MARKER = 'explicit'\n")
    assert load_roles(str(f)).MARKER == "explicit"


def test_env_var_is_used_when_no_path(tmp_path, monkeypatch):
    f = tmp_path / "envroles.py"
    f.write_text("MARKER = 'env'\n")
    monkeypatch.setenv("EXEC_ROLES", str(f))
    assert load_roles().MARKER == "env"


def test_explicit_path_beats_env_var(tmp_path, monkeypatch):
    env_f = tmp_path / "envroles.py"
    env_f.write_text("MARKER = 'env'\n")
    arg_f = tmp_path / "argroles.py"
    arg_f.write_text("MARKER = 'arg'\n")
    monkeypatch.setenv("EXEC_ROLES", str(env_f))
    assert load_roles(str(arg_f)).MARKER == "arg"


def test_cwd_exec_roles_is_picked_up(tmp_path, monkeypatch):
    monkeypatch.delenv("EXEC_ROLES", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "exec_roles.py").write_text("MARKER = 'cwd'\n")
    assert load_roles().MARKER == "cwd"


def test_falls_back_to_example_roster(tmp_path, monkeypatch):
    monkeypatch.delenv("EXEC_ROLES", raising=False)
    monkeypatch.chdir(tmp_path)
    module = load_roles()
    assert module.__name__ == "exec_org.roles"
