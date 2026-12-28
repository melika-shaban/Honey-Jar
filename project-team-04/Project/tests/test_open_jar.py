"""Implementer unit tests for get_latest_note (issue 23)."""
import logging
import os
import sys
from unittest.mock import MagicMock

import pytest

# app.py imports "from todo import ...", so src/ has to be on the import path.
SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import src.app as app_module
import src.todo as todo

def make_connection(fetchone=None, execute_error=None):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = fetchone
    if execute_error is not None:
        cursor.execute.side_effect = execute_error
    return connection, cursor
TEST_USER_ID = 1

def test_get_latest_note_returns_tuple(monkeypatch):
    row = {"id": 7, "content": "Sunny walk", "created_at": "2026-11-12 09:00:00"}
    connection, _ = make_connection(fetchone=row)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.get_latest_note(TEST_USER_ID) == (7, "Sunny walk", "2026-11-12 09:00:00")


def test_get_latest_note_empty_jar_returns_none(monkeypatch):
    connection, _ = make_connection(fetchone=None)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.get_latest_note(TEST_USER_ID) is None


def test_get_latest_note_closes_connection(monkeypatch):
    connection, _ = make_connection(fetchone=None)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    todo.get_latest_note(TEST_USER_ID)

    connection.close.assert_called_once_with()

# ---- get_latest_note ----

def test_query_asks_for_newest_note_only(monkeypatch):
    connection, cursor = make_connection()
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    todo.get_latest_note(TEST_USER_ID)

    sql = cursor.execute.call_args[0][0]
    assert "ORDER BY created_at DESC" in sql
    assert "LIMIT 1" in sql


def test_database_error_is_raised_and_connection_still_closed(monkeypatch):
    connection, _ = make_connection(execute_error=RuntimeError("db down"))
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    with pytest.raises(RuntimeError):
        todo.get_latest_note(TEST_USER_ID)

    connection.close.assert_called_once_with()


def test_empty_jar_is_logged(monkeypatch, caplog):
    connection, _ = make_connection()
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    with caplog.at_level(logging.INFO, logger=todo.logger.name):
        todo.get_latest_note(TEST_USER_ID)

    assert "jar is empty" in caplog.text


# ---- /open-jar route ----

@pytest.fixture
def client(monkeypatch):
    for name, value in [("DB_HOST", "x"), ("DB_PORT", "3306"), ("DB_NAME", "x"),
                        ("DB_USER", "x"), ("DB_PASSWORD", "x")]:
        monkeypatch.setenv(name, value)
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = []
    cursor.fetchone.return_value = {"total": 0}
    monkeypatch.setattr(app_module.pymysql, "connect", lambda **kwargs: connection)
    monkeypatch.setattr(app_module.todo, "get_writing_streak", lambda user_id: 0)
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


def test_open_jar_shows_the_latest_note(client, monkeypatch):
    monkeypatch.setattr(app_module.todo, "get_latest_note",
                        lambda user_id: (7, "Sunny walk", "2026-11-12 09:00:00"))
    with client.session_transaction() as flask_session:
        flask_session["user_id"] = TEST_USER_ID

    response = client.get("/open-jar")

    assert response.status_code == 200
    assert b"Sunny walk" in response.data


def test_open_jar_empty_shows_friendly_message(client, monkeypatch):
    monkeypatch.setattr(app_module.todo, "get_latest_note", lambda user_id: None)
    with client.session_transaction() as flask_session:
        flask_session["user_id"] = TEST_USER_ID

    response = client.get("/open-jar")

    assert response.status_code == 200
    assert b"Your jar is still filling up" in response.data
