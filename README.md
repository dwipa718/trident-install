# trident-py

A lightweight CLI scaffolder for Flask apps with file-based routing and a SQLite CRUD starter.

## Install

```bash
pip install .
```

## Create an app

```bash
trident create trident-app my-app
cd my-app
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:3000.

## Included

- File-based pages: `pages/about.html` becomes `/about`.
- Dynamic pages: `pages/blog/[slug].html` becomes `/blog/<slug>`.
- Shared Jinja layouts and components.
- A small SQLite-backed Tasks CRUD example at `/tasks` (list, create, edit, delete).
- SQLite uses Python's standard library; no database server or ORM is needed.

The database is created automatically in `instance/app.db`.

## Configuration and safety

Set `TRIDENT_SECRET_KEY` to a long, random value before deploying. The development fallback key is not suitable for production. The built-in Flask development server is for local development only; use a production WSGI server for deployment.

The CRUD form uses a session-bound CSRF token and parameterized SQL queries. Extend the example to fit your own data model and authorization requirements.

## Publish to PyPI

```bash
pip install build twine
python -m build
twine upload dist/*
```
