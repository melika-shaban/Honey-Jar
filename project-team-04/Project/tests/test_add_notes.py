"""Tester tests for add_note (issue 16: add gratitude note).

Written from the user story's acceptance criteria, not from the code:
  * Saving a note stores it in the database with a timestamp
  * An empty note is rejected with a friendly message ("Write something sweet first!")
  * Tests cover saving and empty input

Test names follow the pattern test_<function>_<what is being varied>.
"""
import os
from datetime import timedelta
from unittest.mock import MagicMock

import pytest

import src.todo as todo
from src.todo import add_note, get_db_connection

FRIENDLY_EMPTY_MESSAGE = "Write something sweet first!"
SUCCESS_MESSAGE = "Note added successfully"
TEST_USER_ID = 1

# The notes table is not defined in schema.sql yet. Change this if the
# implementer's timestamp column has a different name.
TIMESTAMP_COLUMN = "created_at"

# Every note written by the live-database tests starts with this, so cleanup
# only touches rows these tests created.
PREFIX = "test-gratitude-"

needs_db = pytest.mark.skipif(
    os.environ.get("SE101_NO_DB"),
    reason="no database available in this environment",
)


# ==================
# MOCKED UNIT TESTS
# ==================
def make_connection():
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    return connection, cursor


def test_add_note_saves_content(monkeypatch):
    connection, cursor = make_connection()
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert add_note("Sunny walk with friends", TEST_USER_ID) == SUCCESS_MESSAGE

    cursor.execute.assert_called_once()
    query, values = cursor.execute.call_args.args
    assert "INSERT INTO notes" in query
    assert "%s" in query  # parameterised, not string-formatted
    assert values == ("Sunny walk with friends", TEST_USER_ID)
    connection.commit.assert_called_once_with()
    connection.close.assert_called_once_with()


@pytest.mark.parametrize("empty", ["", "   ", "\n\t", " \n "])
def test_add_note_rejects_empty_with_friendly_message(monkeypatch, empty):
    get_connection = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_connection)

    assert add_note(empty, TEST_USER_ID) == FRIENDLY_EMPTY_MESSAGE
    get_connection.assert_not_called()


@pytest.mark.parametrize("empty", ["", "   ", "\n\t"])
def test_add_note_empty_never_touches_database(monkeypatch, empty):
    get_connection = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_connection)

    add_note(empty, TEST_USER_ID)

    get_connection.assert_not_called()


def test_add_note_strips_surrounding_whitespace(monkeypatch):
    connection, cursor = make_connection()
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert add_note("  hot chocolate  \n", TEST_USER_ID) == SUCCESS_MESSAGE

    _, values = cursor.execute.call_args.args
    assert values == ("hot chocolate", TEST_USER_ID)


def test_add_note_keeps_inner_whitespace(monkeypatch):
    connection, cursor = make_connection()
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    add_note("line one\nline two", TEST_USER_ID)

    _, values = cursor.execute.call_args.args
    assert values == ("line one\nline two", TEST_USER_ID)


def test_add_note_reraises_database_error(monkeypatch):
    connection, cursor = make_connection()
    cursor.execute.side_effect = RuntimeError("database unavailable")
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    with pytest.raises(RuntimeError, match="database unavailable"):
        add_note("A good day", TEST_USER_ID)

    connection.commit.assert_not_called()
    connection.close.assert_called_once_with()


def test_add_note_none_is_rejected_with_friendly_message(monkeypatch):
    """A missing form field arrives as None; it should be treated as empty."""
    get_connection = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_connection)

    assert add_note(None, TEST_USER_ID) == FRIENDLY_EMPTY_MESSAGE
    get_connection.assert_not_called()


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


def db_now():
    """Current time according to the database server."""
    return run_query("SELECT NOW() AS now")[0]["now"]


def count_notes():
    return run_query("SELECT COUNT(*) AS n FROM notes")[0]["n"]


@pytest.fixture
def clean_notes():
    """Remove this file's test notes before and after each test."""
    run_query("DELETE FROM notes WHERE content LIKE %s", (PREFIX + "%",))
    try:
        yield
    finally:
        run_query("DELETE FROM notes WHERE content LIKE %s", (PREFIX + "%",))


@needs_db
def test_add_note_stores_row_with_timestamp(clean_notes):
    text = PREFIX + "saved"
    # Use the database's own clock: it stores times in its time zone (UTC),
    # which can be hours away from this machine's local time.
    before = db_now() - timedelta(minutes=1)

    assert add_note(text, TEST_USER_ID) == SUCCESS_MESSAGE

    rows = run_query(
        f"SELECT content, {TIMESTAMP_COLUMN} AS stamp FROM notes WHERE content = %s",
        (text,),
    )
    assert len(rows) == 1
    assert rows[0]["content"] == text
    stamp = rows[0]["stamp"]
    assert stamp is not None, "note was saved without a timestamp"
    assert before <= stamp <= db_now() + timedelta(minutes=1)


@needs_db
@pytest.mark.parametrize("empty", ["", "   "])
def test_add_note_empty_leaves_table_unchanged(clean_notes, empty):
    before = count_notes()

    add_note(empty, TEST_USER_ID)

    assert count_notes() == before


@needs_db
@pytest.mark.parametrize(
    "suffix",
    [
        "I'm grateful for \"quotes\"",
        "honey 🍯 and sunshine ☀️",
        "'; DROP TABLE notes; --",
        "x" * 200,
    ],
)
def test_add_note_round_trips_special_characters(clean_notes, suffix):
    text = PREFIX + suffix

    assert add_note(text, TEST_USER_ID) == SUCCESS_MESSAGE

    rows = run_query("SELECT content FROM notes WHERE content = %s", (text,))
    assert [row["content"] for row in rows] == [text]


@needs_db
def test_add_note_allows_duplicate_notes(clean_notes):
    text = PREFIX + "same memory twice"

    assert add_note(text, TEST_USER_ID) == SUCCESS_MESSAGE
    assert add_note(text, TEST_USER_ID) == SUCCESS_MESSAGE

    rows = run_query("SELECT content FROM notes WHERE content = %s", (text,))
    assert len(rows) == 2
