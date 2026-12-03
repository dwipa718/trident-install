from pathlib import Path

from trident.cli import _format_display_name, _is_unsafe_delete_target, main


def test_format_display_name():
    assert _format_display_name("my-awesome_app") == "My Awesome App"


def test_list_templates(capsys):
    assert main(["list"]) == 0
    assert "trident-app" in capsys.readouterr().out


def test_version(capsys):
    try:
        main(["--version"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "trident" in capsys.readouterr().out.lower()


def test_doctor(capsys):
    assert main(["doctor"]) == 0
    output = capsys.readouterr().out
    assert "Python" in output
    assert "SQLite available" in output


def test_force_refuses_current_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert _is_unsafe_delete_target(Path(".")) == "the current working directory"


def test_force_allows_child_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert _is_unsafe_delete_target(tmp_path / "generated-app") is None



def test_generate_crud_resource_writes_schema(tmp_path, monkeypatch):
    from trident.cli import main

    (tmp_path / "app.py").write_text("# generated app", encoding="utf-8")
    (tmp_path / "core").mkdir()
    (tmp_path / "core" / "crud.py").write_text("# engine", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert main(["generate", "crud", "products", "--fields", "name:string,price:decimal"]) == 0
    schema = (tmp_path / "resources" / "products.json").read_text(encoding="utf-8")
    assert '"name"' in schema
    assert '"decimal"' in schema


def test_generate_crud_rejects_unsafe_fields(tmp_path, monkeypatch, capsys):
    from trident.cli import main

    (tmp_path / "app.py").write_text("# generated app", encoding="utf-8")
    (tmp_path / "core").mkdir()
    (tmp_path / "core" / "crud.py").write_text("# engine", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    assert main(["generate", "crud", "products", "--fields", "name:string; DROP TABLE users"]) == 2
    assert "invalid field" in capsys.readouterr().err


def test_upgrade_uses_current_python_and_reinstalls_source(monkeypatch, capsys):
    from types import SimpleNamespace
    import trident.cli as cli

    calls = []

    def fake_run(command, check):
        calls.append((command, check))
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(cli, "__version__", "0.2.0")
    monkeypatch.setattr("trident.cli.__import__", __import__, raising=False)
    import subprocess
    monkeypatch.setattr(subprocess, "run", fake_run)

    assert main(["upgrade"]) == 0
    command, check = calls[0]
    assert command[:3] == [cli.sys.executable, "-m", "pip"]
    assert "--force-reinstall" in command
    assert "--no-deps" in command
    assert command[-1].endswith("feature/professional-lightweight-core")
    assert check is False
    assert "upgrade completed" in capsys.readouterr().out.lower()


def test_update_is_upgrade_alias(monkeypatch):
    import trident.cli as cli

    monkeypatch.setattr(cli, "upgrade_trident", lambda: 7)
    assert main(["update"]) == 7
