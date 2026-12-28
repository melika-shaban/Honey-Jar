"""Tester tests for log in and log out (issue 28).

Tests are written from the log in / log out acceptance criteria:
  * The correct username and password log the user in and open the home page.
  * A wrong username or password shows "Wrong username or password."
  * Log out ends the session and returns to the login page.
  * Logged-out visitors trying to open any other page are sent to the login page.
  * The session secret key comes from an environment variable.
"""
import importlib.util
import logging
import os
import sys
from unittest.mock import MagicMock

import pytest
from werkzeug.security import generate_password_hash

# app.py imports "from todo import ...", so src/ has to be on the import path.
SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import app as honey_app
import todo as todo

WRONG = "Wrong username or password."
PASSWORD = "s3cr3tPass!"


def make_connection(fetchone=None, execute_error=None):
    """Create a mock PyMySQL connection and context-managed cursor."""
    conn = MagicMock()
    cursor = conn.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = fetchone
    cursor.fetchall.return_value = []
    if execute_error is not None:
        cursor.execute.side_effect = execute_error
    return conn, cursor


def user_row(user_id=5, password=PASSWORD):
    return {"id": user_id, "password": generate_password_hash(password)}


@pytest.fixture
def client():
    honey_app.app.config["TESTING"] = True
    honey_app.app.config["SECRET_KEY"] = "test-secret-key"
    with honey_app.app.test_client() as test_client:
        yield test_client


@pytest.fixture
def logged_in(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 5
    return client


@pytest.fixture
def fake_home_page(monkeypatch):
    """Stub the database calls the home page makes, so it can render."""
    conn, cursor = make_connection()
    cursor.fetchone.return_value = {"total": 0}
    monkeypatch.setattr(honey_app.pymysql, "connect", lambda **kwargs: conn)
    monkeypatch.setattr(honey_app, "get_daily_note", lambda user_id: None)
    monkeypatch.setattr(honey_app.todo, "get_writing_streak", lambda user_id: 0)
    monkeypatch.setattr(honey_app.todo, "get_labels", lambda user_id: [])
    monkeypatch.setattr(honey_app.todo, "get_edited_times", lambda note_ids, user_id: {})
    return cursor


# ---- todo.verify_user unit tests ----


def test_verify_user_success_returns_id_and_strips_username(monkeypatch):
    conn, cursor = make_connection(fetchone=user_row(user_id=9))
    monkeypatch.setattr(todo, "get_db_connection", lambda: conn)

    assert todo.verify_user("  honeybee  ", PASSWORD) == (9, "Logged in")

    sql, params = cursor.execute.call_args[0]
    assert "FROM users" in sql
    assert "%s" in sql
    assert params == ("honeybee",)
    conn.close.assert_called_once_with()


def test_verify_user_unknown_username(monkeypatch):
    conn, _ = make_connection(fetchone=None)
    monkeypatch.setattr(todo, "get_db_connection", lambda: conn)

    assert todo.verify_user("nobody", PASSWORD) == (None, WRONG)
    conn.close.assert_called_once_with()


def test_verify_user_wrong_password(monkeypatch):
    conn, _ = make_connection(fetchone=user_row())
    monkeypatch.setattr(todo, "get_db_connection", lambda: conn)

    assert todo.verify_user("honeybee", "not-the-password") == (None, WRONG)
    conn.close.assert_called_once_with()


def test_verify_user_password_is_case_sensitive(monkeypatch):
    conn, _ = make_connection(fetchone=user_row())
    monkeypatch.setattr(todo, "get_db_connection", lambda: conn)

    assert todo.verify_user("honeybee", PASSWORD.upper()) == (None, WRONG)


def test_verify_user_unknown_and_wrong_password_give_same_message(monkeypatch):
    unknown_conn, _ = make_connection(fetchone=None)
    monkeypatch.setattr(todo, "get_db_connection", lambda: unknown_conn)
    unknown = todo.verify_user("nobody", PASSWORD)

    wrong_conn, _ = make_connection(fetchone=user_row())
    monkeypatch.setattr(todo, "get_db_connection", lambda: wrong_conn)
    wrong = todo.verify_user("honeybee", "bad")

    assert unknown == wrong == (None, WRONG)


@pytest.mark.parametrize(
    ("username", "password"),
    [
        ("", PASSWORD),
        ("   ", PASSWORD),
        (None, PASSWORD),
        ("honeybee", ""),
        ("honeybee", None),
    ],
)
def test_verify_user_rejects_empty_fields_without_db(monkeypatch, username, password):
    get_conn = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_conn)

    assert todo.verify_user(username, password) == (None, WRONG)
    get_conn.assert_not_called()


def test_verify_user_db_error_closes_connection(monkeypatch):
    conn, _ = make_connection(execute_error=RuntimeError("db failure"))
    monkeypatch.setattr(todo, "get_db_connection", lambda: conn)

    with pytest.raises(RuntimeError, match="db failure"):
        todo.verify_user("honeybee", PASSWORD)

    conn.close.assert_called_once_with()


def test_verify_user_failed_login_logged_without_password(monkeypatch, caplog):
    conn, _ = make_connection(fetchone=user_row())
    monkeypatch.setattr(todo, "get_db_connection", lambda: conn)

    with caplog.at_level(logging.DEBUG, logger=todo.logger.name):
        todo.verify_user("honeybee", "typo-password")

    assert "failed login" in caplog.text
    assert "typo-password" not in caplog.text


# ---- Flask /login route tests ----


def test_get_login_renders_form(client):
    response = client.get("/login")

    assert response.status_code == 200
    assert b'name="username"' in response.data
    assert b'name="password"' in response.data
    assert b"Log out" not in response.data


def test_correct_login_sets_session_and_redirects_home(client, monkeypatch):
    calls = []

    def fake_verify(username, password):
        calls.append((username, password))
        return 12, "Logged in"

    monkeypatch.setattr(honey_app.todo, "verify_user", fake_verify)

    response = client.post(
        "/login", data={"username": "honeybee", "password": PASSWORD}
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    assert calls == [("honeybee", PASSWORD)]
    with client.session_transaction() as sess:
        assert sess["user_id"] == 12


def test_correct_login_opens_home_page_with_log_out_button(
    client, monkeypatch, fake_home_page
):
    monkeypatch.setattr(honey_app.todo, "verify_user", lambda u, p: (12, "Logged in"))

    response = client.post(
        "/login",
        data={"username": "honeybee", "password": PASSWORD},
        follow_redirects=True,
    )

    assert response.status_code == 200
    assert response.request.path == "/"
    assert b"Log out" in response.data
    # The home page only loads the logged-in user's notes.
    note_query, note_params = fake_home_page.execute.call_args_list[-1].args
    assert "WHERE user_id = %s" in note_query
    assert note_params == (12, 11)


def test_login_replaces_old_session_data(client, monkeypatch):
    with client.session_transaction() as sess:
        sess["leftover"] = "from a previous visitor"
    monkeypatch.setattr(honey_app.todo, "verify_user", lambda u, p: (12, "Logged in"))

    client.post("/login", data={"username": "honeybee", "password": PASSWORD})

    with client.session_transaction() as sess:
        assert sess["user_id"] == 12
        assert "leftover" not in sess


@pytest.mark.parametrize(
    ("username", "password"),
    [("honeybee", "wrong-password"), ("nobody", PASSWORD)],
)
def test_wrong_login_shows_message_without_session(client, monkeypatch, username, password):
    conn, _ = make_connection(fetchone=user_row() if username == "honeybee" else None)
    monkeypatch.setattr(todo, "get_db_connection", lambda: conn)

    response = client.post("/login", data={"username": username, "password": password})

    assert response.status_code == 200
    assert WRONG.encode() in response.data
    with client.session_transaction() as sess:
        assert "user_id" not in sess


def test_login_with_missing_fields_shows_message(client, monkeypatch):
    get_conn = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_conn)

    response = client.post("/login", data={})

    assert response.status_code == 200
    assert WRONG.encode() in response.data
    get_conn.assert_not_called()


def test_wrong_login_message_is_not_repeated_on_next_visit(client, monkeypatch):
    monkeypatch.setattr(honey_app.todo, "verify_user", lambda u, p: (None, WRONG))
    client.post("/login", data={"username": "honeybee", "password": "bad"})

    response = client.get("/login")

    assert WRONG.encode() not in response.data


def test_logged_in_user_visiting_login_goes_home(logged_in, monkeypatch):
    verify = MagicMock()
    monkeypatch.setattr(honey_app.todo, "verify_user", verify)

    response = logged_in.get("/login")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    verify.assert_not_called()


# ---- Flask /logout route tests ----


def test_logout_clears_session_and_returns_to_login(logged_in):
    response = logged_in.post("/logout")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    with logged_in.session_transaction() as sess:
        assert "user_id" not in sess


def test_after_logout_notes_are_no_longer_reachable(logged_in, monkeypatch):
    view_notes = MagicMock(return_value=[])
    monkeypatch.setattr(honey_app, "view_notes_newest", view_notes)

    logged_in.post("/logout")
    response = logged_in.get("/notes")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    view_notes.assert_not_called()


def test_logout_follow_redirect_shows_login_page(logged_in):
    response = logged_in.post("/logout", follow_redirects=True)

    assert response.status_code == 200
    assert response.request.path == "/login"
    assert b'name="password"' in response.data
    assert b"Log out" not in response.data


def test_logout_requires_post(logged_in):
    response = logged_in.get("/logout")

    assert response.status_code == 405
    with logged_in.session_transaction() as sess:
        assert sess["user_id"] == 5


def test_logout_when_already_logged_out_goes_to_login(client):
    response = client.post("/logout")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_header_shows_log_out_button_when_logged_in(logged_in, monkeypatch):
    monkeypatch.setattr(honey_app, "view_notes_newest", MagicMock(return_value=[]))
    monkeypatch.setattr(honey_app.todo, "get_labels", lambda user_id: [])

    response = logged_in.get("/notes")

    assert response.status_code == 200
    assert b'action="/logout"' in response.data
    assert b"Log out" in response.data


# ---- Logged-out access tests ----


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/"),
        ("get", "/notes"),
        ("get", "/open-jar"),
        ("get", "/edit-note/1"),
        ("post", "/notes"),
        ("post", "/edit-note/1"),
        ("post", "/delete-note/1"),
        ("get", "/page-that-does-not-exist"),
    ],
)
def test_logged_out_visitor_is_sent_to_login(client, monkeypatch, method, path):
    for name in ["add_note", "update_note", "delete_note", "get_note", "get_latest_note"]:
        monkeypatch.setattr(todo, name, MagicMock())

    response = getattr(client, method)(path, follow_redirects=False)

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    for name in ["add_note", "update_note", "delete_note", "get_note", "get_latest_note"]:
        getattr(todo, name).assert_not_called()


@pytest.mark.parametrize(
    "path", ["/login", "/signup", "/static/css/style.css"]
)
def test_public_pages_open_without_login(client, path):
    response = client.get(path)

    assert response.status_code == 200


# ---- Configuration tests ----


def test_secret_key_comes_from_environment(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "key-from-environment")
    spec = importlib.util.spec_from_file_location(
        "app_secret_key_check", os.path.join(SRC_DIR, "app.py")
    )
    fresh_app = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fresh_app)

    assert fresh_app.app.config["SECRET_KEY"] == "key-from-environment"
