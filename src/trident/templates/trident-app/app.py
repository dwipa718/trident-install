"""File-based Flask app with a small, dependency-free SQLite CRUD example."""
import hmac
import json
from contextlib import contextmanager
import os
import platform
import re
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import (
    Flask, abort, flash, jsonify, redirect, render_template, request,
    session, url_for,
)
from jinja2 import FileSystemLoader

from core.crud import create_crud_blueprint

APP_NAME = "My App"
BASE = Path(__file__).parent
PAGES = BASE / "pages"
INSTANCE = BASE / "instance"
DATABASE = INSTANCE / "app.db"
RESOURCE_DIR = BASE / "resources"
DYNAMIC_SEGMENT_RE = re.compile(r"^\[([A-Za-z_][A-Za-z0-9_]*)\]$")

app = Flask(__name__)
app.secret_key = os.environ.get("TRIDENT_SECRET_KEY") or "dev-only-change-me"
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
app.jinja_loader = FileSystemLoader(str(BASE))
_route_cache = None


def load_crud_resources():
    resources = {}
    if RESOURCE_DIR.exists():
        for config_path in sorted(RESOURCE_DIR.glob("*.json")):
            with config_path.open(encoding="utf-8") as config_file:
                resources[config_path.stem] = json.load(config_file)
    return resources


CRUD_RESOURCES = load_crud_resources()
if CRUD_RESOURCES:
    app.register_blueprint(create_crud_blueprint(DATABASE, CRUD_RESOURCES), url_prefix="/manage")


@contextmanager
def get_db():
    INSTANCE.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def csrf_token():
    token = session.get("_csrf_token")
    if token is None:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


@app.context_processor
def inject_csrf_token():
    return {"csrf_token": csrf_token}


@app.before_request
def protect_task_posts():
    if request.method == "POST" and (request.path.startswith("/tasks") or request.path.startswith("/manage/")):
        expected = session.get("_csrf_token", "")
        supplied = request.form.get("_csrf_token", "")
        if not expected or not hmac.compare_digest(expected, supplied):
            abort(400, description="Invalid or missing CSRF token")


def discover_pages():
    routes = []
    for f in sorted(PAGES.rglob("*.html")):
        rel = f.relative_to(PAGES).with_suffix("")
        if any(part.startswith("_") for part in rel.parts) or rel.name == "404":
            continue
        parts = list(rel.parts)
        if parts[-1] == "index":
            parts.pop()
        segments = []
        is_dynamic = False
        for part in parts:
            match = DYNAMIC_SEGMENT_RE.match(part)
            if match:
                is_dynamic = True
                segments.append(("param", match.group(1)))
            else:
                segments.append(("static", part))
        url = "/" + "/".join(
            f"<{value}>" if kind == "param" else value
            for kind, value in segments
        )
        label = parts[-1].replace("-", " ").title() if parts else "Home"
        routes.append({
            "url": url, "template": f.relative_to(BASE).as_posix(),
            "label": label, "segments": segments, "is_dynamic": is_dynamic,
        })
    routes.sort(key=lambda route: (route["is_dynamic"], -len(route["segments"]), route["url"]))
    return routes


def get_routes():
    global _route_cache
    if app.debug or _route_cache is None:
        _route_cache = discover_pages()
    return _route_cache


def match_page(req_path):
    req_parts = [part for part in req_path.strip("/").split("/") if part]
    for route in get_routes():
        if len(route["segments"]) != len(req_parts):
            continue
        params, matched = {}, True
        for (kind, value), req_part in zip(route["segments"], req_parts):
            if kind == "static" and value != req_part:
                matched = False
                break
            if kind == "param":
                params[value] = req_part
        if matched:
            return route["template"], params
    return None, {}


@app.context_processor
def inject_globals():
    top_level = [
        {"url": route["url"], "label": route["label"]}
        for route in get_routes()
        if not route["is_dynamic"] and route["url"].count("/") <= 1
    ]
    return {"nav_links": top_level, "app_name": APP_NAME, "crud_resources": CRUD_RESOURCES}


@app.get("/api/hello")
def hello():
    return jsonify(
        message="Hello from Flask",
        python=platform.python_version(),
        time=datetime.now(timezone.utc).strftime("%H:%M:%S UTC"),
    )


def load_tasks():
    with get_db() as db:
        return db.execute("SELECT * FROM tasks ORDER BY id DESC").fetchall()


def task_return_target():
    target = request.form.get("next", "/tasks")
    return target if target in ("/", "/tasks") else "/tasks"


@app.get("/tasks")
def list_tasks():
    return render_template("pages/tasks.html", tasks=load_tasks())


@app.route("/tasks/new", methods=["GET", "POST"])
def create_task():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("A task title is required.", "error")
        else:
            with get_db() as db:
                db.execute("INSERT INTO tasks (title) VALUES (?)", (title,))
            flash("Task created.", "success")
            return redirect(task_return_target())
    return render_template("pages/task_form.html", task=None)


@app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
def edit_task(task_id):
    with get_db() as db:
        task = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if task is None:
            abort(404)
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            if not title:
                flash("A task title is required.", "error")
            else:
                db.execute("UPDATE tasks SET title = ? WHERE id = ?", (title, task_id))
                flash("Task updated.", "success")
                return redirect(task_return_target())
    return render_template("pages/task_form.html", task=task)


@app.post("/tasks/<int:task_id>/toggle")
def toggle_task(task_id):
    with get_db() as db:
        db.execute(
            "UPDATE tasks SET done = CASE done WHEN 0 THEN 1 ELSE 0 END WHERE id = ?",
            (task_id,),
        )
    return redirect(task_return_target())


@app.post("/tasks/<int:task_id>/update")
def update_task_inline(task_id):
    title = request.form.get("title", "").strip()
    if not title:
        flash("A task title is required.", "error")
    else:
        with get_db() as db:
            cursor = db.execute(
                "UPDATE tasks SET title = ? WHERE id = ?", (title, task_id)
            )
        if cursor.rowcount == 0:
            abort(404)
        flash("Task updated.", "success")
    return redirect(task_return_target())


@app.post("/tasks/<int:task_id>/delete")
def delete_task(task_id):
    with get_db() as db:
        db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    flash("Task deleted.", "success")
    return redirect(task_return_target())


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_page(path):
    template, params = match_page(path)
    if template is None:
        abort(404)
    if path == "":
        params["tasks"] = load_tasks()
    return render_template(template, **params)


@app.errorhandler(404)
def not_found(_):
    return render_template("pages/404.html"), 404


if __name__ == "__main__":
    app.run(debug=True, port=3000)
