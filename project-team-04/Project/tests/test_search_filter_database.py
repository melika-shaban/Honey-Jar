import os
import sys
from unittest.mock import patch, MagicMock
import pytest

SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import src.todo as todo

@patch("src.todo.get_db_connection")
def test_view_notes_newest_basic(mock_get_db):
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    
    mock_get_db.return_value = mock_conn
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    mock_conn.cursor.return_value.__exit__.return_value = None
    
    mock_cursor.fetchall.return_value = [
        {"id": 1, "content": "Happy day", "created_at": "2026-06-01"}
    ]

    result = todo.view_notes_newest(user_id=123)

    mock_cursor.execute.assert_called_once()
    executed_query, executed_params = mock_cursor.execute.call_args[0]
    
    assert "WHERE user_id = %s" in executed_query
    assert executed_params == (123,)
    assert len(result) == 1

@patch("src.todo.get_db_connection")
def test_view_notes_newest_with_search_and_label(mock_get_db):
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    
    mock_get_db.return_value = mock_conn
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    mock_conn.cursor.return_value.__exit__.return_value = None

    todo.view_notes_newest(
        user_id=123,
        search_term="sunshine",
        limit=5
    )

    mock_cursor.execute.assert_called_once()
    executed_query, executed_params = mock_cursor.execute.call_args[0]

    assert "AND content LIKE %s" in executed_query
    assert "LIMIT %s" in executed_query
    assert executed_params == (123, "%sunshine%", 5)
    
@patch("src.todo.get_db_connection")
def test_view_notes_newest_wildcard_escaping(mock_get_db):
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    
    mock_get_db.return_value = mock_conn
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    mock_conn.cursor.return_value.__exit__.return_value = None

    todo.view_notes_newest(
        user_id=123,
        search_term="100%"
    )

    mock_cursor.execute.assert_called_once()
    executed_query, executed_params = mock_cursor.execute.call_args[0]

    assert executed_params == (123, "%100\\%%")