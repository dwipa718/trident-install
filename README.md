# trident-py

CLI scaffolder for file-based routing Flask apps (`trident-app`).

## Install

From local source:

```bash
pip install .
```

Or once published to PyPI:

```bash
pip install -U trident-py
```

## Create a new app

```bash
trident create trident-app my-app
```

You can also run it via `python -m` or the shorthand command:

```bash
python -m trident create trident-app my-app
# or
create-trident-app my-app
```

Zero-install (npx-style) with `uv`:

```bash
uvx --from trident-py trident create trident-app my-app
```

List templates, or overwrite an existing app directory:

```bash
trident list
trident create trident-app my-app --force   # refuses cwd, its parents, $HOME and /
```

## What you get

- `pages/*.html` become routes: `pages/about.html` -> `/about`, `pages/blog/index.html` -> `/blog`
- Dynamic segments: `pages/blog/[slug].html` -> `/blog/<slug>` (`slug` is passed to the template)
- Files or folders starting with `_` are not routed
- New pages are picked up live in debug mode; routes are cached otherwise

## Publish to PyPI

```bash
pip install build twine
python -m build
twine upload dist/*
```