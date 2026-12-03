"""End-to-end tests for the generated starter application."""

import importlib.util
import sys
from pathlib import Path

import pytest
from jinja2 import FileSystemLoader

STARTER = (
    Path(__file__).parents[1]
    / "src"
    / "trident"
    / "templates"
    / "trident-app"
)
sys.path.insert(0, str(STARTER))
SPEC = importlib.util.spec_from_file_location("trident_starter_app", STARTER / "app.py")
starter = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(starter)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(starter, "INSTANCE", tmp_path)
    monkeypatch.setattr(starter, "DATABASE", tmp_path / "test.db")
    monkeypatch.setattr(starter, "PAGES", STARTER / "pages")
    monkeypatch.setattr(starter.app, "jinja_loader", FileSystemLoader(str(STARTER)))
    starter.app.config.update(TESTING=True, SECRET_KEY="test-secret")
    starter._route_cache = None
    with starter.app.test_client() as test_client:
        yield test_client


def csrf(client):
    client.get("/")
    with client.session_transaction() as session:
        return session["_csrf_token"]


def test_welcome_page_renders_crud_workspace(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Your first CRUD workspace" in response.data
    assert b"What needs to get done?" in response.data


def test_welcome_page_create_update_complete_delete(client):
    token = csrf(client)

    created = client.post(
        "/tasks/new",
        data={"_csrf_token": token, "next": "/", "title": "Ship Trident"},
        follow_redirects=True,
    )
    assert created.status_code == 200
    assert b"Ship Trident" in created.data

    task_id = starter.load_tasks()[0]["id"]
    updated = client.post(
        f"/tasks/{task_id}/update",
        data={"_csrf_token": token, "next": "/", "title": "Ship Trident 0.2"},
        follow_redirects=True,
    )
    assert updated.status_code == 200
    assert b"Ship Trident 0.2" in updated.data

    completed = client.post(
        f"/tasks/{task_id}/toggle",
        data={"_csrf_token": token, "next": "/"},
        follow_redirects=True,
    )
    assert completed.status_code == 200
    assert starter.load_tasks()[0]["done"] == 1

    deleted = client.post(
        f"/tasks/{task_id}/delete",
        data={"_csrf_token": token, "next": "/"},
        follow_redirects=True,
    )
    assert deleted.status_code == 200
    assert starter.load_tasks() == []


def test_crud_rejects_missing_csrf_token(client):
    response = client.post(
        "/tasks/new",
        data={"next": "/", "title": "Should not be saved"},
    )
    assert response.status_code == 400
    assert starter.load_tasks() == []
