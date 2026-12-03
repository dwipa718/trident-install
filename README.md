# Trident

**A lightweight, developer-first Flask application starter.**

Trident helps you start small web applications quickly: file-based pages, reusable Jinja components, a SQLite CRUD example, and a clean command-line workflow. It uses Flask rather than trying to replace it.

> Trident is currently in alpha. APIs and project conventions may change before 1.0.

## Why Trident?

- **Lightweight:** SQLite comes with Python; no database server or ORM is required.
- **Simple:** one command creates a working Flask project.
- **Familiar:** standard Flask, Jinja, Python, HTML, CSS, and JavaScript.
- **Mobile-friendly workflow:** installation from a source archive does not require Git.
- **Extendable:** keep the generated project and change anything you need.

## Requirements

- Python 3.10 or newer
- pip
- Internet access for installation

## Install

### Recommended: install from the GitHub source archive

Trident can be installed directly from GitHub without installing Git. This is the recommended method for Pydroid 3 and other environments where the Git executable may not be available.

**Install the latest development branch:**

```bash
python -m pip install --upgrade pip setuptools wheel
python -m pip install --no-cache-dir https://codeload.github.com/dwipa718/trident-install/zip/refs/heads/feature/professional-lightweight-core
```

The command above installs the current development branch. It is not a stable release. Once a stable release is published, its installation command and version will be documented separately.

### Update an existing installation

Once Trident is installed, update it directly from the same Python environment:

```bash
trident upgrade
```

The shorter alias also works:

```bash
trident update
```

These commands reinstall the latest code from the development branch using the Python interpreter that runs Trident. They update the Trident CLI package only; they do not modify files inside projects you have already generated. In Pydroid 3, run the command in the Pydroid terminal. If the command is not refreshed after upgrading, restart the terminal.

### Verify the installation

```bash
trident --version
trident doctor
trident upgrade
trident --help
```

### Install from a local checkout

If you have downloaded or cloned the repository:

```bash
python -m pip install .
```

### Pydroid 3 quick start

1. Open Pydroid 3 and its Terminal.
2. Install Trident using the GitHub source archive command above.
3. Create a project:

   ```bash
   trident create trident-app my-app
   cd my-app
   ```

4. Install the generated app's dependencies and start it:

   ```bash
   python -m pip install -r requirements.txt
   python app.py
   ```

5. Open `http://127.0.0.1:3000` in the browser on your device.

You can use Pydroid's managed Python interpreter without creating a virtual environment. If a command is not found after installation, close and reopen the terminal, then verify that the Trident package was installed into the same interpreter used by the terminal.

## Create your first app

```bash
trident create trident-app my-app
cd my-app
python -m venv .venv
```

Activate the virtual environment, then install the app's dependencies:

```bash
# Linux / macOS
source .venv/bin/activate

# Windows
.venv\\Scripts\\activate

python -m pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:3000.

On Pydroid 3, you can skip creating a virtual environment if you prefer to use Pydroid's managed interpreter. Run the commands from the Pydroid terminal.

## CLI

```bash
trident --help
trident --version
trident list
trident doctor
trident upgrade
trident create trident-app my-app
```

The `doctor` command prints Python, platform, Flask, and SQLite availability.

## What's in the starter?

- File-based Jinja pages: `pages/about.html` becomes `/about`.
- Dynamic page segments: `pages/blog/[slug].html` becomes `/blog/<slug>`.
- Shared layouts and reusable Jinja macros.
- A SQLite-backed task manager at `/tasks` with create, list, edit, complete, and delete operations.
- Parameterized SQL, session-bound CSRF tokens, and automatic database initialization.
- A small JSON endpoint at `/api/hello`.

SQLite data is stored in `instance/app.db`.

## Generate your own CRUD resources

From the root of a generated project, run:

```bash
trident generate crud products --fields name:string,price:decimal,description:text
```

Supported field types: `string`, `text`, `integer`, `decimal`, `boolean`, and `date`. Field names and resource names are validated before they are used in SQL. Generated resource definitions are stored as JSON in `resources/` and loaded when the app starts.

Restart the application, then open `/manage/products/`. Trident creates the SQLite table on first access and provides create, list, search, edit, and delete screens. Generated resource links also appear on the welcome page.

Schema changes are intentionally explicit: changing a resource definition does not automatically migrate an existing SQLite table. Back up your database and handle schema changes deliberately.

## Project structure

```text
my-app/
├── app.py
├── requirements.txt
├── pages/
├── layouts/
├── components/
├── static/
└── instance/       # created automatically; local database
```

## Configuration and deployment

Set a long, random `TRIDENT_SECRET_KEY` environment variable before deployment. The starter's development fallback key is not suitable for production. Set `debug=False` and run behind a production WSGI server when deploying; never expose Flask's development server to the public internet.

The sample task manager is intentionally small. Add authentication and authorization before exposing private records to multiple users.

## Development

```bash
python -m pip install -e ".[dev]"
pytest
ruff check .
```

## License

No open-source license has been declared yet. Until a license is added, standard copyright applies; do not assume the project is available for unrestricted reuse.
