"""Implementer unit tests for create_user (issue 27)."""
from unittest.mock import MagicMock

import src.todo as todo
from src.todo import create_user


def make_connection(fetchone=None, lastrowid=5):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = fetchone
    cursor.lastrowid = lastrowid
    return connection, cursor


def test_create_user_success_returns_id(monkeypatch):
    connection, _ = make_connection(fetchone=None, lastrowid=7)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert create_user("alice", "secret") == (7, "Account created")


def test_create_user_stores_hash_not_plain_password(monkeypatch):
    connection, cursor = make_connection(fetchone=None)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    create_user("alice", "secret")

    insert_values = cursor.execute.call_args_list[-1].args[1]
    assert insert_values[0] == "alice"
    assert insert_values[1] != "secret"