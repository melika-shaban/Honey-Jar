"""Tester tests for delete_note (issue 21: delete a gratitude note).

Written from the acceptance criteria:
  * A confirmed delete removes the note from the database
  * Cancelling the confirmation leaves the note untouched
  * Tests cover a successful delete and a note id that doesn't exist
"""
import os
from unittest.mock import MagicMock

import pytest

import src.todo as todo
from src.todo import add_note, delete_note, get_db_connection

SUCCESS = "Note deleted successfully"
CANCELLED = "Delete cancelled"
MISSING = "Error: Note does not exist"
TEST_USER_ID = 1

# Every note created by the live-database tests starts with this, so cleanup
# only touches rows these tests created.
PREFIX = "test-delete-"

needs_db = pytest.mark.skipif(
    os.environ.get("SE101_NO_DB"),
    reason="no database available in this environment",
)


# ==================
# MOCKED UNIT TESTS
# ==================
def make_connection(rowcount=1):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.rowcount = rowcount
    return connection, cursor


def test_delete_note_confirmed_removes_note(monkeypatch):
    connection, cursor = make_connection(rowcount=1)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert delete_note(5, TEST_USER_ID, confirmed=True) == SUCCESS

    cursor.execute.assert_called_once()
    query, values = cursor.execute.call_args.args
    assert "DELETE FROM notes" in query
    assert "%s" in query  # parameterised
    assert values == (5, TEST_USER_ID)
    connection.commit.assert_called_once_with()
    connection.close.assert_called_once_with()


def test_delete_note_query_is_limited_to_one_id(monkeypatch):
    connection, cursor = make_connection(rowcount=1)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    delete_note(5, TEST_USER_ID, confirmed=True)

    query = cursor.execute.call_args.args[0]
    assert "WHERE id" in query  # never deletes the whole table


def test_delete_note_cancelled_leaves_note_untouched(monkeypatch):
    get_connection = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_connection)

    assert delete_note(5, TEST_USER_ID, confirmed=False) == CANCELLED
    get_connection.assert_not_called()


def test_delete_note_defaults_to_not_confirmed(monkeypatch):
    get_connection = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_connection)

    assert delete_note(5, TEST_USER_ID) == CANCELLED
    get_connection.assert_not_called()


def test_delete_note_missing_id_returns_error(monkeypatch):
    connection, _ = make_connection(rowcount=0)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert delete_note(9999, TEST_USER_ID, confirmed=True) == MISSING

    connection.commit.assert_not_called()
    connection.close.assert_called_once_with()


def test_delete_note_only_deletes_the_requested_id(monkeypatch):
    connection, cursor = make_connection(rowcount=1)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    delete_note(12, TEST_USER_ID, confirmed=True)

    assert cursor.execute.call_count == 1
    assert cursor.execute.call_args.args[1] == (12, TEST_USER_ID)


def test_delete_note_reraises_database_error(monkeypatch):
    connection, cursor = make_connection()
    cursor.execute.side_effect = RuntimeError("database unavailable")
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    with pytest.raises(RuntimeError, match="database unavailable"):
        delete_note(5, TEST_USER_ID, confirmed=True)

    connection.commit.assert_not_called()
    connection.close.assert_called_once_with()


# ==========================
# LIVE DATABASE INTEGRATION
# ==========================
def run_query(sql, params=()):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()
    finally:
        conn.close()


@pytest.fixture
def clean_notes():
    """Remove this file's test notes before and after each test."""
    run_query("DELETE FROM notes WHERE content LIKE %s", (PREFIX + "%",))
    try:
        yield
    finally:
        run_query("DELETE FROM notes WHERE content LIKE %s", (PREFIX + "%",))


@needs_db
def test_delete_note_removes_row_from_database(clean_notes):
    text = PREFIX + "remove me"
    add_note(text, TEST_USER_ID)
    note_id = run_query("SELECT id FROM notes WHERE content = %s", (text,))[0]["id"]

    assert delete_note(note_id, TEST_USER_ID, confirmed=True) == SUCCESS
    assert len(run_query("SELECT id FROM notes WHERE id = %s", (note_id,))) == 0


@needs_db
def test_delete_note_cancelled_keeps_row_in_database(clean_notes):
    text = PREFIX + "keep me"
    add_note(text, TEST_USER_ID)
    note_id = run_query("SELECT id FROM notes WHERE content = %s", (text,))[0]["id"]

    assert delete_note(note_id, TEST_USER_ID, confirmed=False) == CANCELLED
    assert len(run_query("SELECT id FROM notes WHERE id = %s", (note_id,))) == 1