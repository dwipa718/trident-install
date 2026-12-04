"""Command-line interface for the Trident project scaffolder."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from importlib import resources
from pathlib import Path

from trident import __version__

DEFAULT_TEMPLATE = "trident-app"
TEXT_EXTENSIONS = {".py", ".html", ".css", ".js", ".md", ".txt", ".json", ".toml", ".yml", ".yaml"}


def _templates_root():
    return resources.files("trident").joinpath("templates")


def _available_templates() -> list[str]:
    return sorted(
        entry.name
        for entry in _templates_root().iterdir()
        if entry.is_dir() and not entry.name.startswith("__")
    )


def _format_display_name(project_name: str) -> str:
    return project_name.replace("-", " ").replace("_", " ").strip().title() or "My App"


def _is_unsafe_delete_target(target_dir: Path) -> str | None:
    """Return a reason when --force must not delete a directory."""
    resolved = target_dir.resolve()
    cwd = Path.cwd().resolve()
    home = Path.home().resolve()

    if resolved == resolved.parent:
        return "the filesystem root"
    if resolved == cwd:
        return "the current working directory"
    if resolved in cwd.parents:
        return "a parent of the current working directory"
    if resolved == home or resolved in home.parents:
        return "the home directory or one of its parents"
    return None


def _copy_traversable(src, dst: Path, slug: str, display_name: str) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    app_name_literal = json.dumps(display_name)

    for item in src.iterdir():
        if item.name == "__pycache__":
            continue
        target = dst / item.name
        if item.is_dir():
            _copy_traversable(item, target, slug, display_name)
            continue

        raw = item.read_bytes()
        if target.suffix.lower() in TEXT_EXTENSIONS or target.name == ".gitignore":
            text = raw.decode("utf-8")
            if target.suffix.lower() == ".py":
                text = text.replace('"My App"', app_name_literal)
            text = text.replace("my-flask-app", slug).replace("My App", display_name)
            target.write_text(text, encoding="utf-8", newline="\n")
        else:
            target.write_bytes(raw)


def scaffold(template_name: str, app_name: str, force: bool = False) -> int:
    templates = _available_templates()
    if template_name not in templates:
        message = "Error: unknown template {!r}. Available templates: {}".format(
            template_name, ", ".join(templates) or "(none)"
        )
        print(message, file=sys.stderr)
        return 2

    target_dir = Path(app_name).expanduser().resolve()
    if target_dir.exists() and not target_dir.is_dir():
        print(f"Error: target '{target_dir}' exists and is not a directory.", file=sys.stderr)
        return 2

    if target_dir.exists() and any(target_dir.iterdir()):
        if not force:
            print(
                f"Error: target directory '{target_dir}' is not empty. "
                "Use --force only if you intend to replace its contents.",
                file=sys.stderr,
            )
            return 2
        reason = _is_unsafe_delete_target(target_dir)
        if reason:
            print(f"Error: refusing to delete {reason}: '{target_dir}'.", file=sys.stderr)
            return 2
        shutil.rmtree(target_dir)

    template_root = _templates_root().joinpath(template_name)
    _copy_traversable(
        template_root, target_dir, target_dir.name, _format_display_name(target_dir.name)
    )

    print(f"\n  TRIDENT  {__version__}")
    print(f"  Created {template_name} at {target_dir}\n")
    print("  Next steps")
    print(f"    cd {app_name}")
    print("    python -m venv .venv")
    print("    # Activate .venv, then:")
    print("    python -m pip install -r requirements.txt")
    print("    python app.py")
    print("\n  Open http://127.0.0.1:3000\n")
    return 0



FIELD_TYPES = {"string", "text", "integer", "decimal", "boolean", "date"}


def generate_crud_resource(resource_name: str, fields_spec: str) -> int:
    """Write a declarative resource file into the current Trident project."""
    if (
        not re.fullmatch(r"[a-z][a-z0-9_]{0,47}", resource_name)
        or resource_name.startswith("sqlite_")
        or resource_name in {"tasks", "users"}
    ):
        print("Error: resource name must be a non-reserved lowercase identifier.", file=sys.stderr)
        return 2
    project = Path.cwd()
    if not (project / "app.py").is_file() or not (project / "core" / "crud.py").is_file():
        print("Error: run this command from the root of a Trident-generated project.", file=sys.stderr)
        return 2
    fields = []
    seen = set()
    for item in fields_spec.split(","):
        try:
            name, kind = item.strip().split(":", 1)
        except ValueError:
            print(f"Error: invalid field '{item}'. Use name:type.", file=sys.stderr)
            return 2
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,47}", name) or name == "id" or name in seen:
            print(f"Error: invalid or duplicate field name '{name}'.", file=sys.stderr)
            return 2
        if kind not in FIELD_TYPES:
            print(f"Error: unsupported type '{kind}'. Choose from {', '.join(sorted(FIELD_TYPES))}.", file=sys.stderr)
            return 2
        seen.add(name)
        fields.append({"name": name, "type": kind, "label": name.replace("_", " ").title(), "required": True})
    if not fields:
        print("Error: provide at least one field.", file=sys.stderr)
        return 2
    resource_dir = project / "resources"
    resource_dir.mkdir(exist_ok=True)
    destination = resource_dir / f"{resource_name}.json"
    if destination.exists():
        print(f"Error: resource '{resource_name}' already exists.", file=sys.stderr)
        return 2
    payload = {"label": resource_name.replace("_", " ").title(), "fields": fields}
    destination.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Created resource '{resource_name}' at {destination}")
    print(f"After restarting your app, manage it at /manage/{resource_name}/")
    return 0


def upgrade_trident() -> int:
    """Upgrade the Trident CLI in the Python environment running it."""
    source = (
        "https://codeload.github.com/dwipa718/trident-install/zip/refs/heads/"
        "feature/professional-lightweight-core"
    )
    command = [
        sys.executable,
        "-m",
        "pip",
        "install",
        "--upgrade",
        "--force-reinstall",
        "--no-cache-dir",
        "--no-deps",
        source,
    ]
    print(f"Upgrading Trident {__version__} using {sys.executable}...")
    try:
        result = subprocess.run(command, check=False)
    except OSError as exc:
        print(f"Error: could not start pip: {exc}", file=sys.stderr)
        return 1
    if result.returncode != 0:
        print("Error: Trident upgrade failed. See the pip output above.", file=sys.stderr)
        return result.returncode
    print("Trident upgrade completed. Restart the terminal if the command is not refreshed.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trident",
        description="Build clean, lightweight Flask applications.",
    )
    parser.add_argument("-V", "--version", action="version", version=f"trident {__version__}")
    subparsers = parser.add_subparsers(dest="command")

    create = subparsers.add_parser("create", help="Create a project from a starter template")
    create.add_argument("template", help=f"Template name (available: {', '.join(_available_templates())})")
    create.add_argument("app_name", help="Target directory, for example my-app")
    create.add_argument("-f", "--force", action="store_true", help="Replace a non-empty target directory")

    generate = subparsers.add_parser("generate", help="Generate application resources")
    generators = generate.add_subparsers(dest="generator")
    crud = generators.add_parser("crud", help="Generate a SQLite CRUD resource")
    crud.add_argument("name", help="Resource name, for example products")
    crud.add_argument("--fields", required=True, help="Comma-separated name:type fields")

    subparsers.add_parser("list", help="List available starter templates")
    subparsers.add_parser("doctor", help="Check the local Python environment")
    subparsers.add_parser("upgrade", aliases=["update"], help="Upgrade Trident in this Python environment")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "create":
        return scaffold(args.template, args.app_name, force=args.force)
    if args.command == "generate" and args.generator == "crud":
        return generate_crud_resource(args.name, args.fields)
    if args.command == "list":
        for name in _available_templates():
            print(name)
        return 0
    if args.command in {"upgrade", "update"}:
        return upgrade_trident()
    if args.command == "doctor":
        import importlib.util
        import platform

        print(f"Trident {__version__}")
        print(f"Python {platform.python_version()} ({sys.executable})")
        print(f"Platform: {platform.platform()}")
        print(f"Flask available: {'yes' if importlib.util.find_spec('flask') else 'no'}")
        print(f"SQLite available: {'yes' if importlib.util.find_spec('sqlite3') else 'no'}")
        return 0

    parser.print_help()
    return 0


def create_default_app(argv: list[str] | None = None) -> int:
    """Entry point for create-trident-app <app_name>."""
    parser = argparse.ArgumentParser(
        prog="create-trident-app",
        description="Create a new Trident Flask project.",
    )
    parser.add_argument("app_name", help="Target directory, for example my-app")
    parser.add_argument("-f", "--force", action="store_true", help="Replace a non-empty target directory")
    args = parser.parse_args(argv)
    return scaffold(DEFAULT_TEMPLATE, args.app_name, force=args.force)
