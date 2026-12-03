"""Schema-driven SQLite CRUD routes for generated Trident applications.

The engine deliberately uses only Flask and Python's standard library.
"""
from __future__ import annotations

import math
import re
import sqlite3
from datetime import date
from pathlib import Path
from contextlib import contextmanager

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]{0,47}$")
FIELD_TYPES = {
    "string": "TEXT",
    "text": "TEXT",
    "integer": "INTEGER",
    "decimal": "REAL",
    "boolean": "INTEGER",
    "date": "TEXT",
}


def validate_resources(resources):
    """Validate resource metadata before using it in SQL or route generation."""
    clean = {}
    for resource_name, definition in resources.items():
        if (
            not IDENTIFIER.fullmatch(resource_name)
            or resource_name.startswith("sqlite_")
            or resource_name in {"tasks", "users"}
        ):
            raise ValueError(f"Invalid or reserved resource name: {resource_name!r}")
        fields = definition.get("fields", [])
        if not isinstance(fields, list) or not fields:
            raise ValueError(f"Resource {resource_name!r} must define at least one field")
        seen = set()
        normalized = []
        for field in fields:
            name = field.get("name", "")
            kind = field.get("type", "string")
            if not IDENTIFIER.fullmatch(name) or name == "id" or name in seen:
                raise ValueError(f"Invalid or duplicate field name: {name!r}")
            if kind not in FIELD_TYPES:
                raise ValueError(f"Unsupported field type {kind!r} for {name!r}")
            seen.add(name)
            normalized.append({
                "name": name,
                "label": field.get("label") or name.replace("_", " ").title(),
                "type": kind,
                "required": bool(field.get("required", True)),
            })
        clean[resource_name] = {
            "label": definition.get("label") or resource_name.replace("_", " ").title(),
            "fields": normalized,
        }
    return clean


def create_crud_blueprint(database_path: Path, resources: dict):
    """Build a blueprint exposing list/create/read/update/delete for each resource."""
    resources = validate_resources(resources)
    blueprint = Blueprint("trident_crud", __name__, template_folder="templates")

    @contextmanager
    def connection():
        database_path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(database_path)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def ensure_table(resource_name):
        definition = resources[resource_name]
        columns = []
        for field in definition["fields"]:
            sql_type = FIELD_TYPES[field["type"]]
            nullable = " NOT NULL" if field["required"] else ""
            columns.append(f'"{field["name"]}" {sql_type}{nullable}')
        statement = (
            f'CREATE TABLE IF NOT EXISTS "{resource_name}" '
            f'(id INTEGER PRIMARY KEY AUTOINCREMENT, {", ".join(columns)})'
        )
        with connection() as db:
            db.execute(statement)

    def get_resource(resource_name):
        if resource_name not in resources:
            abort(404)
        ensure_table(resource_name)
        return resources[resource_name]

    def clean_values(definition):
        values = {}
        errors = []
        for field in definition["fields"]:
            name, kind = field["name"], field["type"]
            raw = request.form.get(name, "").strip()
            if not raw:
                if field["required"]:
                    errors.append(f'{field["label"]} is required.')
                values[name] = None
                continue
            try:
                if kind == "integer":
                    values[name] = int(raw)
                elif kind == "decimal":
                    number = float(raw)
                    if not math.isfinite(number):
                        raise ValueError
                    values[name] = number
                elif kind == "boolean":
                    if raw.lower() not in ("0", "1", "true", "false", "yes", "no", "on", "off"):
                        raise ValueError
                    values[name] = 1 if raw.lower() in ("1", "true", "yes", "on") else 0
                elif kind == "date":
                    date.fromisoformat(raw)
                    values[name] = raw
                else:
                    values[name] = raw
            except ValueError:
                errors.append(f'{field["label"]} has an invalid {kind} value.')
        return values, errors

    @blueprint.get("/<resource_name>/")
    def index(resource_name):
        definition = get_resource(resource_name)
        query = request.args.get("q", "").strip()
        params = []
        sql = f'SELECT * FROM "{resource_name}"'
        searchable = [f for f in definition["fields"] if f["type"] in ("string", "text")]
        if query and searchable:
            sql += " WHERE " + " OR ".join(f'"{f["name"]}" LIKE ?' for f in searchable)
            params = [f"%{query}%"] * len(searchable)
        sql += " ORDER BY id DESC LIMIT 200"
        with connection() as db:
            records = db.execute(sql, params).fetchall()
        return render_template(
            "crud/list.html", resource=definition, resource_name=resource_name,
            records=records, query=query,
        )

    @blueprint.route("/<resource_name>/new", methods=["GET", "POST"])
    def create(resource_name):
        definition = get_resource(resource_name)
        if request.method == "POST":
            values, errors = clean_values(definition)
            if errors:
                for error in errors:
                    flash(error, "error")
            else:
                names = list(values)
                placeholders = ", ".join("?" for _ in names)
                columns = ", ".join(f'"{name}"' for name in names)
                with connection() as db:
                    db.execute(
                        f'INSERT INTO "{resource_name}" ({columns}) VALUES ({placeholders})',
                        [values[name] for name in names],
                    )
                flash(f'{definition["label"]} record created.', "success")
                return redirect(url_for("trident_crud.index", resource_name=resource_name))
        return render_template(
            "crud/form.html", resource=definition, resource_name=resource_name,
            record=None, values=request.form,
        )

    @blueprint.route("/<resource_name>/<int:record_id>/edit", methods=["GET", "POST"])
    def edit(resource_name, record_id):
        definition = get_resource(resource_name)
        with connection() as db:
            found = db.execute(
                f'SELECT * FROM "{resource_name}" WHERE id = ?', (record_id,)
            ).fetchone()
        if found is None:
            abort(404)
        record = dict(found)
        if request.method == "POST":
            values, errors = clean_values(definition)
            if errors:
                for error in errors:
                    flash(error, "error")
                form_values = request.form
            else:
                assignments = ", ".join(f'"{name}" = ?' for name in values)
                with connection() as db:
                    db.execute(
                        f'UPDATE "{resource_name}" SET {assignments} WHERE id = ?',
                        [*values.values(), record_id],
                    )
                flash(f'{definition["label"]} record updated.', "success")
                return redirect(url_for("trident_crud.index", resource_name=resource_name))
        else:
            form_values = record
        return render_template(
            "crud/form.html", resource=definition, resource_name=resource_name,
            record=record, values=form_values,
        )

    @blueprint.post("/<resource_name>/<int:record_id>/delete")
    def delete(resource_name, record_id):
        definition = get_resource(resource_name)
        with connection() as db:
            cursor = db.execute(
                f'DELETE FROM "{resource_name}" WHERE id = ?', (record_id,)
            )
            if cursor.rowcount == 0:
                abort(404)
        flash(f'{definition["label"]} record deleted.', "success")
        return redirect(url_for("trident_crud.index", resource_name=resource_name))

    return blueprint
