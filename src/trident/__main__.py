"""Allow running via `python -m trident ...`."""

from trident.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
