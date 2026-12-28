"""Tester tests for view_notes_newest.

Tests are written from the notes-list acceptance criteria:
  * Saved notes are returned newest first.
  * Each result contains the note id, content, and timestamp.
  * An empty notes table returns no notes.
"""
import os
from datetime import datetime
from unittest.mock import MagicMock

import pytest

import src.todo as todo
from src.todo import get_db_connection

needs_db = pytest.mark.skipif(
    os.environ.get("SE101_NO_DB"),
    reason="no database available in this environment",
)

PREFIX = "test-view-notes-newest-"
TEST_USER_ID = 1


# ==================
# MOCKED UNIT TESTS
# ==================
def make_connection(rows=None):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = rows if rows is not None else []
    return connection, cursor


def test_view_notes_newest_returns_note_rows(monkeypatch):
    connection, cursor = make_connection(
        [
            {
                "id": 2,
                "content": "newest",
                "created_at": datetime(2026, 10, 5, 10, 0, 0),
            },
            {
                "id": 1,
                "content": "oldest",
                "created_at": datetime(2026, 10, 1, 10, 0, 0),
            },
        ]
    )
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.view_notes_newest(TEST_USER_ID) == [
        {"id": 2, "content": "newest", "created_at": datetime(2026, 10, 5, 10, 0, 0)},
        {"id": 1, "content": "oldest", "created_at": datetime(2026, 10, 1, 10, 0, 0)},
    ]

    cursor.execute.assert_called_once()
    query = cursor.execute.call_args.args[0]
    assert "SELECT id, content, created_at" in query
    assert "FROM notes" in query
    assert "ORDER BY created_at DESC, content ASC, id ASC" in query
    connection.close.assert_called_once_with()


def test_view_notes_newest_returns_no_notes_for_empty_result(monkeypatch):
    connection, cursor = make_connection()
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert not todo.view_notes_newest(TEST_USER_ID)

    cursor.fetchall.assert_called_once_with()
    connection.close.assert_called_once_with()


def test_view_notes_newest_reraises_database_error(monkeypatch):
    connection, cursor = make_connection()
    cursor.execute.side_effect = RuntimeError("database unavailable")
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    with pytest.raises(RuntimeError, match="database unavailable"):
        todo.view_notes_newest(TEST_USER_ID)

    connection.close.assert_called_once_with()


# ==========================
# LIVE DATABASE INTEGRATION
# ==========================
def run_query(sql, params=()):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()
    finally:
        connection.close()


@pytest.fixture
def clean_notes():
    """Remove only notes created by these tests before and after each test."""
    run_query("DELETE FROM notes WHERE content LIKE %s", (PREFIX + "%",))
    try:
        yield
    finally:
        run_query("DELETE FROM notes WHERE content LIKE %s", (PREFIX + "%",))


@needs_db
def test_view_notes_newest_orders_live_notes(clean_notes):
    rows = [
        (PREFIX + "oldest", datetime(2026, 10, 1, 10, 0, 0)),
        (PREFIX + "newest", datetime(2026, 10, 5, 10, 0, 0)),
        (PREFIX + "middle", datetime(2026, 10, 3, 10, 0, 0)),
    ]
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO notes (content, created_at, user_id) VALUES (%s, %s, %s)",
                [(content, created_at, TEST_USER_ID) for content, created_at in rows],
            )
    finally:
        connection.close()

    notes = todo.view_notes_newest(TEST_USER_ID)

    assert notes
    # The database is shared, so other notes may be listed too. Only check
    # that this test's notes come back newest first.
    assert [
        (note["content"], note["created_at"])
        for note in notes
        if note["content"].startswith(PREFIX)
    ] == [
        (PREFIX + "newest", datetime(2026, 10, 5, 10, 0, 0)),
        (PREFIX + "middle", datetime(2026, 10, 3, 10, 0, 0)),
        (PREFIX + "oldest", datetime(2026, 10, 1, 10, 0, 0)),
    ]
