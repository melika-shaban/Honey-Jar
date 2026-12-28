import os
import sys

import logging
from unittest.mock import MagicMock

import pytest
from werkzeug.security import check_password_hash

# app.py imports "from todo import ...", so src/ has to be on the import path.
SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import app as honey_app
import todo as todo


def make_connection(fetchone=None, lastrowid=42, execute_error=None):
    """Create a mock PyMySQL connection and context-managed cursor."""
    conn = MagicMock()
    cursor = conn.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = fetchone
    cursor.lastrowid = lastrowid
    if execute_error is not None:
        cursor.execute.side_effect = execute_error
    return conn, cursor


@pytest.fixture
def client():
    honey_app.app.config["TESTING"] = True
    honey_app.app.config["SECRET_KEY"] = "test-secret-key"
    with honey_app.app.test_client() as test_client:
        yield test_client


# ---- todo.create_user unit tests ----


def test_create_user_success_hashes_password_and_strips_username(monkeypatch):
    conn, cursor = make_connection(fetchone=None, lastrowid=7)
    monkeypatch.setattr(todo, "get_db_connection", lambda: conn)

    user_id, message = todo.create_user("  honeybee  ", "s3cr3tPass!")

    assert user_id == 7
    assert message == "Account created"

    insert_sql, insert_params = cursor.execute.call_args_list[1][0]
    assert insert_sql.startswith("INSERT INTO users")
    assert insert_params[0] == "honeybee"
    assert insert_params[1] != "s3cr3tPass!"
    assert check_password_hash(insert_params[1], "s3cr3tPass!")
    conn.close.assert_called_once_with()


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("", "password123"),
        ("   ", "password123"),
        (None, "password123"),
        ("alice", ""),
        ("alice", None),
    ],
)
def test_create_user_rejects_empty_fields_without_db(monkeypatch, username, password):
    get_conn = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_conn)

    user_id, message = todo.create_user(username, password)

    assert user_id is None
    assert message == "Please enter a username and a password."
    get_conn.assert_not_called()


def test_create_user_duplicate_username(monkeypatch, caplog):
    conn, cursor = make_connection(fetchone={"id": 1})
    monkeypatch.setattr(todo, "get_db_connection", lambda: conn)

    with caplog.at_level(logging.WARNING, logger=todo.logger.name):
        user_id, message = todo.create_user("existing_user", "password123")

    assert user_id is None
    assert message == "That username is taken. Try another!"
    assert cursor.execute.call_count == 1
    assert "username taken" in caplog.text
    conn.close.assert_called_once_with()


def test_create_user_db_error_closes_connection(monkeypatch):
    conn, _ = make_connection(execute_error=RuntimeError("db failure"))
    monkeypatch.setattr(todo, "get_db_connection", lambda: conn)

    with pytest.raises(RuntimeError, match="db failure"):
        todo.create_user("alice", "password123")

    conn.close.assert_called_once_with()


# ---- Flask /signup route & session tests ----


def test_get_signup_renders_page(client):
    response = client.get("/signup")
    assert response.status_code == 200


def test_post_signup_success_sets_session_and_redirects(client, monkeypatch):
    monkeypatch.setattr(
        honey_app.todo, "create_user", lambda u, p: (12, "Account created")
    )

    response = client.post(
        "/signup",
        data={"username": "newuser", "password": "strongpassword"},
        follow_redirects=False,
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    with client.session_transaction() as sess:
        assert sess["user_id"] == 12


def test_post_signup_failure_flashes_message_without_setting_session(client, monkeypatch):
    monkeypatch.setattr(
        honey_app.todo,
        "create_user",
        lambda u, p: (None, "That username is taken. Try another!"),
    )

    response = client.post(
        "/signup",
        data={"username": "takenuser", "password": "strongpassword"},
    )

    assert response.status_code == 200
    assert b"That username is taken. Try another!" in response.data
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_protected_routes_redirect_when_logged_out(client):
    for path in ["/", "/notes", "/open-jar", "/edit-note/1"]:
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")