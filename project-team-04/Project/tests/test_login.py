"""Minimum implementer tests for log in and log out (issue 28).

One test per acceptance criterion, plus the password check itself.
Edge cases are left for the tester.
"""
from unittest.mock import MagicMock

import pytest
from werkzeug.security import generate_password_hash

import app as app_module
import todo

WRONG = "Wrong username or password."


def fake_connection(row):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = row
    return connection


@pytest.fixture
def client():
    app_module.app.config.update(TESTING=True, SECRET_KEY="test-secret")
    return app_module.app.test_client()


def test_verify_user_correct_password(monkeypatch):
    row = {"id": 5, "password": generate_password_hash("hunter2")}
    monkeypatch.setattr(todo, "get_db_connection", lambda: fake_connection(row))

    assert todo.verify_user("sam", "hunter2")[0] == 5


def test_verify_user_wrong_password(monkeypatch):
    row = {"id": 5, "password": generate_password_hash("hunter2")}
    monkeypatch.setattr(todo, "get_db_connection", lambda: fake_connection(row))

    assert todo.verify_user("sam", "not-it") == (None, WRONG)


def test_correct_login_opens_home_page(client, monkeypatch):
    monkeypatch.setattr(todo, "verify_user", lambda u, p: (5, "Logged in"))

    response = client.post("/login", data={"username": "sam", "password": "hunter2"})

    assert response.status_code == 302
    assert response.headers["Location"] == "/"


def test_wrong_login_shows_message(client, monkeypatch):
    monkeypatch.setattr(todo, "verify_user", lambda u, p: (None, WRONG))

    response = client.post("/login", data={"username": "sam", "password": "bad"})

    assert WRONG.encode() in response.data


def test_logout_returns_to_login(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 5

    response = client.post("/logout")

    assert response.headers["Location"] == "/login"


def test_logged_out_visitor_is_sent_to_login(client):
    response = client.get("/notes")

    assert response.headers["Location"] == "/login"
