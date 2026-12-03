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
