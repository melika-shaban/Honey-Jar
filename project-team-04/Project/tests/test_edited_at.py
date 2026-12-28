from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest
import os
import sys

SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)
import todo
from app import app, attach_edited_at

import os, sys
SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

EDITED = datetime(2026, 11, 20, 14, 30)
CREATED = datetime(2026, 11, 1, 9, 0)


def make_fake_conn(fetchall=None, fetchone=None):
    """A fake DB connection whose cursor returns the rows we give it."""
    cursor = MagicMock()
    cursor.fetchall.return_value = fetchall if fetchall is not None else []
    cursor.fetchone.return_value = fetchone
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    return conn, cursor


# ------------------------------------------------------------
# todo.get_edited_times
# ------------------------------------------------------------
def test_get_edited_times_returns_dict_of_edited_notes():
    conn, _ = make_fake_conn(
        fetchall=[{"id": 1, "edited_at": EDITED}, {"id": 3, "edited_at": EDITED}]
    )
    with patch("todo.get_db_connection", return_value=conn):
        result = todo.get_edited_times([1, 2, 3], user_id=7)

    assert result == {1: EDITED, 3: EDITED}
    conn.close.assert_called_once()


def test_get_edited_times_empty_ids_skips_database():
    with patch("todo.get_db_connection") as mock_connect:
        assert todo.get_edited_times([], user_id=7) == {}
        assert todo.get_edited_times(None, user_id=7) == {}
    mock_connect.assert_not_called()


def test_get_edited_times_only_asks_for_this_users_notes():
    conn, cursor = make_fake_conn(fetchall=[])
    with patch("todo.get_db_connection", return_value=conn):
        todo.get_edited_times([1, 2], user_id=7)

    sql, params = cursor.execute.call_args[0]
    assert "user_id = %s" in sql
    assert "edited_at IS NOT NULL" in sql
    assert params == (7, 1, 2)


def test_get_edited_times_ignores_invalid_ids():
    conn, cursor = make_fake_conn(fetchall=[])
    with patch("todo.get_db_connection", return_value=conn):
        todo.get_edited_times(["1", "abc", None, "1"], user_id=7)

    _, params = cursor.execute.call_args[0]
    assert params == (7, 1)  # "abc" and None dropped, duplicate removed


# ------------------------------------------------------------
# todo.update_note
# ------------------------------------------------------------
def test_update_note_sets_edited_at_and_keeps_created_at():
    conn, cursor = make_fake_conn(fetchone={"id": 5})
    with patch("todo.get_db_connection", return_value=conn):
        message = todo.update_note(5, "new text", user_id=7)

    assert message == "Note updated successfully"
    update_sql, update_params = cursor.execute.call_args_list[1][0]
    assert "edited_at = NOW()" in update_sql
    assert "created_at = created_at" in update_sql
    assert update_params == ("new text", 5, 7)
    conn.close.assert_called_once()


def test_update_note_empty_content_does_not_touch_database():
    with patch("todo.get_db_connection") as mock_connect:
        message = todo.update_note(5, "   ", user_id=7)

    assert "can't be empty" in message
    mock_connect.assert_not_called()


def test_update_note_missing_note_is_not_marked_edited():
    conn, cursor = make_fake_conn(fetchone=None)
    with patch("todo.get_db_connection", return_value=conn):
        message = todo.update_note(999, "text", user_id=7)

    assert message == "That note doesn't exist."
    assert cursor.execute.call_count == 1  # only the SELECT, no UPDATE


# ------------------------------------------------------------
# app.attach_edited_at
# ------------------------------------------------------------
def test_attach_edited_at_sets_value_or_none():
    notes = [{"id": 1}, {"id": 2}]
    with patch("todo.get_edited_times", return_value={1: EDITED}):
        attach_edited_at(notes, user_id=7)

    assert notes[0]["edited_at"] == EDITED
    assert notes[1]["edited_at"] is None


def test_attach_edited_at_skips_none_entries():
    notes = [{"id": 1}, None]
    with patch("todo.get_edited_times", return_value={}) as mock_get:
        attach_edited_at(notes, user_id=7)

    mock_get.assert_called_once_with([1], 7)
    assert notes[0]["edited_at"] is None


def test_attach_edited_at_nothing_to_do_skips_lookup():
    with patch("todo.get_edited_times") as mock_get:
        attach_edited_at([None, None], user_id=7)
        attach_edited_at([], user_id=7)
    mock_get.assert_not_called()


# ------------------------------------------------------------
# _note_meta.html macro
# ------------------------------------------------------------
def render_macro(note):
    template = app.jinja_env.from_string(
        '{% import "_note_meta.html" as note_meta %}{{ note_meta.edited(note) }}'
    )
    return template.render(note=note)


def test_macro_shows_edited_label_for_edited_note():
    html = render_macro({"edited_at": EDITED})
    assert "Edited" in html
    assert "edited-label" in html
    assert "2026-11-20" in html


@pytest.mark.parametrize("note", [{"edited_at": None}, {}])
def test_macro_shows_nothing_for_unedited_note(note):
    assert render_macro(note).strip() == ""


# ------------------------------------------------------------
# Notes page end to end (database mocked)
# ------------------------------------------------------------
@pytest.fixture
def client():
    app.config.update(TESTING=True, SECRET_KEY="test-secret")
    with app.test_client() as test_client:
        with test_client.session_transaction() as session:
            session["user_id"] = 7
        yield test_client


def test_notes_page_shows_edited_label_only_on_edited_notes(client):
    rows = [
        {"id": 1, "content": "edited note", "created_at": CREATED},
        {"id": 2, "content": "plain note", "created_at": CREATED},
    ]
    with patch("app.view_notes_newest", return_value=rows), \
         patch("todo.get_labels_for_notes", return_value={}), \
         patch("todo.get_labels", return_value=[]), \
         patch("todo.get_edited_times", return_value={1: EDITED}):
        response = client.get("/notes")

    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert body.count("edited-label") == 1
    assert "Edited 2026-11-20" in body


def test_notes_page_no_label_when_nothing_edited(client):
    rows = [{"id": 1, "content": "plain note", "created_at": CREATED}]
    with patch("app.view_notes_newest", return_value=rows), \
         patch("todo.get_labels_for_notes", return_value={}), \
         patch("todo.get_labels", return_value=[]), \
         patch("todo.get_edited_times", return_value={}):
        response = client.get("/notes")

    assert "edited-label" not in response.get_data(as_text=True)


# ------------------------------------------------------------
# Manual / real-database checks, listed so nothing gets forgotten
# ------------------------------------------------------------
@pytest.mark.skip(reason="Manual: edit a note in the browser; created_at must not change")
def test_manual_created_at_unchanged_in_real_db():
    pass


@pytest.mark.skip(reason="Manual: featured note and 'Most Recent Note' show the label")
def test_manual_home_page_and_jar_note_labels():
    pass
