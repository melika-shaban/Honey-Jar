"""Tester tests for the note length limit (issue 35), from the acceptance criteria."""
import os
import sys
from unittest.mock import MagicMock

import pytest

SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import app as honey_app
import todo

TOO_LONG = "That's a big memory! Keep it under 500 characters."
USER_ID = 7


def make_connection():
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = {"id": 3}
    cursor.lastrowid = 11
    return connection, cursor


def patch_db(monkeypatch):
    connection, cursor = make_connection()
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)
    return connection, cursor


# ---- adding ----
def test_add_note_over_500_is_rejected_without_touching_database(monkeypatch):
    get_connection = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_connection)

    assert todo.add_note("x" * 501, USER_ID) == TOO_LONG
    get_connection.assert_not_called()


def test_add_note_of_exactly_500_saves(monkeypatch):
    connection, cursor = patch_db(monkeypatch)

    assert todo.add_note("x" * 500, USER_ID) == "Note added successfully"
    assert cursor.execute.call_args_list[0].args[1][0] == "x" * 500
    connection.commit.assert_called_once_with()


def test_add_note_of_499_saves(monkeypatch):
    patch_db(monkeypatch)
    assert todo.add_note("x" * 499, USER_ID) == "Note added successfully"


def test_add_note_limit_counts_after_trimming(monkeypatch):
    patch_db(monkeypatch)
    assert todo.add_note("  " + "x" * 500 + "  ", USER_ID) == "Note added successfully"


# ---- editing ----
def test_update_note_over_500_is_rejected_without_touching_database(monkeypatch):
    get_connection = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_connection)

    assert todo.update_note(3, "x" * 501, USER_ID) == TOO_LONG
    get_connection.assert_not_called()


def test_update_note_of_exactly_500_saves(monkeypatch):
    connection, _ = patch_db(monkeypatch)

    assert todo.update_note(3, "x" * 500, USER_ID) == "Note updated successfully"
    connection.commit.assert_called_once_with()


# ---- the routes show the message ----
@pytest.fixture
def client():
    honey_app.app.config.update(TESTING=True, SECRET_KEY="test-secret")
    test_client = honey_app.app.test_client()
    with test_client.session_transaction() as sess:
        sess["user_id"] = USER_ID
    return test_client


def flashes(client):
    with client.session_transaction() as sess:
        return list(sess.get("_flashes", []))


def test_add_route_flashes_too_long_message(client):
    response = client.post("/notes", data={"content": "x" * 501})

    assert response.status_code == 302
    assert any(message == TOO_LONG for _, message in flashes(client))


def test_edit_route_flashes_too_long_message(client):
    response = client.post("/edit-note/3", data={"content": "x" * 501})

    assert response.status_code == 302
    assert any(message == TOO_LONG for _, message in flashes(client))