"""Tests for declarative, schema-driven CRUD resources."""

import sys
from pathlib import Path

import pytest
from flask import Flask, session
from jinja2 import FileSystemLoader

STARTER = Path(__file__).parents[1] / "src" / "trident" / "templates" / "trident-app"
sys.path.insert(0, str(STARTER))
from core.crud import create_crud_blueprint, validate_resources  # noqa: E402


@pytest.fixture()
def crud_client(tmp_path):
    app = Flask(__name__, template_folder=str(STARTER))
    app.config.update(TESTING=True, SECRET_KEY="crud-test")
    app.jinja_loader = FileSystemLoader([
        str(STARTER),
        str(STARTER / "core" / "templates"),
    ])
    definitions = {
        "products": {
            "label": "Products",
            "fields": [
                {"name": "name", "type": "string", "required": True},
                {"name": "price", "type": "decimal", "required": True},
                {"name": "active", "type": "boolean", "required": False},
            ],
        }
    }

    @app.context_processor
    def csrf_context():
        def csrf_token():
            token = session.get("_csrf_token")
            if token is None:
                import secrets
                token = secrets.token_urlsafe(24)
                session["_csrf_token"] = token
            return token
        return {"csrf_token": csrf_token}

    @app.before_request
    def protect_posts():
        if app.testing and __import__("flask").request.method == "POST":
            from flask import request
            expected = session.get("_csrf_token", "")
            supplied = request.form.get("_csrf_token", "")
            if not expected or expected != supplied:
                from flask import abort
                abort(400)

    app.register_blueprint(
        create_crud_blueprint(tmp_path / "records.db", definitions),
        url_prefix="/manage",
    )
    return app.test_client()


def test_resource_schema_rejects_unsafe_identifiers():
    with pytest.raises(ValueError):
        validate_resources({"products; DROP TABLE tasks": {"fields": [{"name": "name"}]}})
    with pytest.raises(ValueError):
        validate_resources({"products": {"fields": [{"name": "id", "type": "string"}]}})


def test_generated_resource_full_crud_flow(crud_client):
    response = crud_client.get("/manage/products/")
    assert response.status_code == 200
    assert b"No records found" in response.data

    with crud_client.session_transaction() as state:
        token = state.get("_csrf_token")
    if not token:
        crud_client.get("/manage/products/new")
        with crud_client.session_transaction() as state:
            token = state["_csrf_token"]

    created = crud_client.post(
        "/manage/products/new",
        data={"_csrf_token": token, "name": "Keyboard", "price": "79.95", "active": "1"},
        follow_redirects=True,
    )
    assert created.status_code == 200
    assert b"Keyboard" in created.data
    assert b"79.95" in created.data

    edited = crud_client.post(
        "/manage/products/1/edit",
        data={"_csrf_token": token, "name": "Mechanical Keyboard", "price": "99.50", "active": "0"},
        follow_redirects=True,
    )
    assert edited.status_code == 200
    assert b"Mechanical Keyboard" in edited.data

    deleted = crud_client.post(
        "/manage/products/1/delete",
        data={"_csrf_token": token},
        follow_redirects=True,
    )
    assert deleted.status_code == 200
    assert b"No records found" in deleted.data


def test_resource_search(crud_client):
    crud_client.get("/manage/products/new")
    with crud_client.session_transaction() as state:
        token = state["_csrf_token"]
    crud_client.post(
        "/manage/products/new",
        data={"_csrf_token": token, "name": "Desk Lamp", "price": "20", "active": "1"},
    )
    response = crud_client.get("/manage/products/?q=Desk")
    assert b"Desk Lamp" in response.data
    assert b"Keyboard" not in response.data
