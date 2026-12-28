"""Unit tests for update_note and get_note (issue 7)."""
import logging
from unittest.mock import MagicMock

import pytest

import src.todo as todo

EMPTY_MESSAGE = "A note can't be empty, add something sweet!"
MISSING_MESSAGE = "That note doesn't exist."
SUCCESS_MESSAGE = "Note updated successfully"
TEST_USER_ID = 1


def make_connection(fetchone=None, execute_error=None):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = fetchone
    if execute_error is not None:
        cursor.execute.side_effect = execute_error
    return connection, cursor


# ---- update_note: success ----

def test_update_note_success(monkeypatch):
    connection, cursor = make_connection(fetchone={"id": 3})
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    result = todo.update_note(3, "Fixed typo", TEST_USER_ID)

    assert result == SUCCESS_MESSAGE
    update_sql, update_params = cursor.execute.call_args[0]
    assert update_sql.startswith("UPDATE notes SET content")
    assert update_params == ("Fixed typo", 3, TEST_USER_ID)
    connection.commit.assert_called_once_with()
    connection.close.assert_called_once_with()


def test_update_note_strips_whitespace(monkeypatch):
    connection, cursor = make_connection(fetchone={"id": 3})
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    todo.update_note(3, "   padded text  ", TEST_USER_ID)

    assert cursor.execute.call_args[0][1] == ("padded text", 3, TEST_USER_ID)


def test_update_note_keeps_original_created_at(monkeypatch):
    connection, cursor = make_connection(fetchone={"id": 3})
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    todo.update_note(3, "New text", TEST_USER_ID)

    update_sql = cursor.execute.call_args[0][0]
    assert "created_at = created_at" in update_sql


# ---- update_note: empty input ----

@pytest.mark.parametrize("bad_content", ["", "   ", "\n\t ", None])
def test_update_note_rejects_empty_input(monkeypatch, bad_content):
    get_connection = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_connection)

    result = todo.update_note(3, bad_content, TEST_USER_ID)

    assert result == EMPTY_MESSAGE
    get_connection.assert_not_called()


def test_update_note_empty_input_is_logged(monkeypatch, caplog):
    monkeypatch.setattr(todo, "get_db_connection", MagicMock())

    with caplog.at_level(logging.WARNING, logger=todo.logger.name):
        todo.update_note(3, "   ", TEST_USER_ID)

    assert "empty" in caplog.text


# ---- update_note: id that doesn't exist ----

def test_update_note_unknown_id(monkeypatch):
    connection, cursor = make_connection(fetchone=None)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    result = todo.update_note(999, "Some text", TEST_USER_ID)

    assert result == MISSING_MESSAGE
    assert cursor.execute.call_count == 1  # only the SELECT, no UPDATE
    connection.commit.assert_not_called()
    connection.close.assert_called_once_with()


# ---- update_note: database failure ----

def test_update_note_database_error_is_raised_and_connection_closed(monkeypatch):
    connection, _ = make_connection(execute_error=RuntimeError("db down"))
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    with pytest.raises(RuntimeError):
        todo.update_note(3, "Some text", TEST_USER_ID)

    connection.close.assert_called_once_with()


# ---- get_note ----

def test_get_note_returns_the_row(monkeypatch):
    row = {"id": 3, "content": "Sunny walk", "created_at": "2026-11-12 09:00:00"}
    connection, cursor = make_connection(fetchone=row)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.get_note(3, TEST_USER_ID) == row
    assert cursor.execute.call_args[0][1] == (3, TEST_USER_ID)
    connection.close.assert_called_once_with()


def test_get_note_unknown_id_returns_none(monkeypatch):
    connection, _ = make_connection(fetchone=None)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.get_note(999, TEST_USER_ID) is None
