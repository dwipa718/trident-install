"""CLI for scaffolding Trident Flask apps."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from importlib import resources
from pathlib import Path

from trident import __version__

DEFAULT_TEMPLATE = "trident-app"
TEXT_EXTENSIONS = {".py", ".html", ".css", ".js", ".md", ".txt", ".json"}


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
    """Return a reason string if deleting target_dir with --force is unsafe."""
    resolved = target_dir.resolve()
    cwd = Path.cwd().resolve()
    home = Path.home().resolve()

    if resolved == resolved.parent:
        return "filesystem root"
    if resolved == cwd:
        return "the current working directory"
    if resolved in cwd.parents:
        return "a parent of the current working directory"
    if resolved == home or resolved in home.parents:
        return "the home directory (or a parent of it)"
    return None


def _copy_traversable(
    src,
    dst: Path,
    slug: str,
    display_name: str,
) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    py_app_name_literal = json.dumps(display_name)

    for item in src.iterdir():
        if item.name == "__pycache__":
            continue
        target = dst / item.name
        if item.is_dir():
            _copy_traversable(item, target, slug, display_name)
        else:
            raw = item.read_bytes()
            if target.suffix.lower() in TEXT_EXTENSIONS or target.name == ".gitignore":
                text = raw.decode("utf-8")
                if target.suffix.lower() == ".py":
                    text = text.replace('"My App"', py_app_name_literal)
                    text = text.replace("my-flask-app", slug)
                else:
                    text = text.replace("my-flask-app", slug)
                    text = text.replace("My App", display_name)
                target.write_text(text, encoding="utf-8")
            else:
                target.write_bytes(raw)


def scaffold(template_name: str, app_name: str, force: bool = False) -> int:
    templates = _available_templates()
    if template_name not in templates:
        print(
            f"Error: unknown template '{template_name}'. "
            f"Available templates: {', '.join(templates)}",
            file=sys.stderr,
        )
        return 1

    target_dir = Path(app_name).expanduser().resolve()
    project_slug = target_dir.name
    display_name = _format_display_name(project_slug)

    if target_dir.exists() and any(target_dir.iterdir()):
        if not force:
            print(
                f"Error: target directory '{app_name}' already exists and is not empty. "
                "Pass --force to overwrite.",
                file=sys.stderr,
            )
            return 1
        unsafe_reason = _is_unsafe_delete_target(target_dir)
        if unsafe_reason is not None:
            print(
                f"Error: refusing to delete '{target_dir}' with --force because it is {unsafe_reason}.",
                file=sys.stderr,
            )
            return 1
        shutil.rmtree(target_dir)

    template_root = _templates_root().joinpath(template_name)
    _copy_traversable(template_root, target_dir, project_slug, display_name)

    print(f"Created {template_name} in {target_dir}\n")
    print("Next steps:")
    print(f"  cd {app_name}")
    print("  python -m venv .venv")
    print("  # Windows: .venv\\Scripts\\activate  |  macOS/Linux: source .venv/bin/activate")
    print("  pip install -r requirements.txt")
    print("  python app.py")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trident",
        description="Scaffold file-based routing Flask apps.",
    )
    parser.add_argument(
        "-V", "--version", action="version", version=f"trident {__version__}"
    )

    subparsers = parser.add_subparsers(dest="command")

    create_parser = subparsers.add_parser(
        "create",
        help="Create a new project from a template",
    )
    create_parser.add_argument(
        "template",
        help=f"Template name (available: {', '.join(_available_templates())})",
    )
    create_parser.add_argument(
        "app_name",
        help="Target directory / app name (e.g. my-app)",
    )
    create_parser.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="Overwrite target directory if it already exists",
    )

    subparsers.add_parser("list", help="List available project templates")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "create":
        return scaffold(args.template, args.app_name, force=args.force)
    if args.command == "list":
        for name in _available_templates():
            print(name)
        return 0

    parser.print_help()
    return 0


def create_default_app(argv: list[str] | None = None) -> int:
    """Entry point for `create-trident-app <app_name>`."""
    parser = argparse.ArgumentParser(
        prog="create-trident-app",
        description="Create a new trident-app Flask project.",
    )
    parser.add_argument("app_name", help="Target directory / app name (e.g. my-app)")
    parser.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="Overwrite target directory if it already exists",
    )
    args = parser.parse_args(argv)
    return scaffold(DEFAULT_TEMPLATE, args.app_name, force=args.force)
