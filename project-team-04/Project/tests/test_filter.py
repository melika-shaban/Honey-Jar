"""Tester tests for #40 (filter notes by label)."""
import os
import sys
from contextlib import ExitStack
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import app as honey_app
import todo

CREATED = datetime(2026, 11, 1, 9, 0)
FAMILY = {"id": 3, "name": "Family"}
WORK = {"id": 4, "name": "Work"}
LABELS = [FAMILY, WORK]
FAMILY_NOTE = {"id": 1, "content": "family note", "created_at": CREATED}
WORK_NOTE = {"id": 2, "content": "work note", "created_at": CREATED}


def make_fake_conn(fetchall=None, fetchone=None):
    """A fake DB connection whose cursor returns the rows we give it."""
    cursor = MagicMock()
    cursor.fetchall.return_value = fetchall if fetchall is not None else []
    cursor.fetchone.return_value = fetchone
    conn = MagicMock()
    conn.cursor.return_value.__enter__.return_value = cursor
    return conn, cursor


# ------------------------------------------------------------
# todo.get_label
# ------------------------------------------------------------
def test_get_label_returns_the_row_scoped_to_user():
    conn, cursor = make_fake_conn(fetchone=FAMILY)
    with patch("todo.get_db_connection", return_value=conn):
        result = todo.get_label("3", user_id=7)

    assert result == FAMILY
    sql, params = cursor.execute.call_args[0]
    assert "user_id = %s" in sql
    assert params == (3, 7)
    conn.close.assert_called_once()


@pytest.mark.parametrize("bad_id", ["abc", "", None])
def test_get_label_invalid_id_skips_database(bad_id):
    with patch("todo.get_db_connection") as mock_connect:
        assert todo.get_label(bad_id, user_id=7) is None
    mock_connect.assert_not_called()


# ------------------------------------------------------------
# todo.view_notes_by_label
# ------------------------------------------------------------
def test_view_notes_by_label_is_scoped_and_newest_first():
    conn, cursor = make_fake_conn(fetchall=[FAMILY_NOTE])
    with patch("todo.get_db_connection", return_value=conn):
        result = todo.view_notes_by_label(7, 3)

    assert result == [FAMILY_NOTE]
    sql, params = cursor.execute.call_args[0]
    assert "n.user_id = %s AND l.user_id = %s AND l.id = %s" in sql
    assert "ORDER BY n.created_at DESC, n.id DESC" in sql
    assert "LIMIT" not in sql
    assert params == (7, 7, 3)
    conn.close.assert_called_once()


def test_view_notes_by_label_no_matches_returns_empty_list():
    conn, _ = make_fake_conn(fetchall=[])
    with patch("todo.get_db_connection", return_value=conn):
        assert todo.view_notes_by_label(7, 3) == []


@pytest.mark.parametrize("bad_id", ["abc", "", None])
def test_view_notes_by_label_invalid_id_returns_empty_without_db(bad_id):
    with patch("todo.get_db_connection") as mock_connect:
        assert todo.view_notes_by_label(7, bad_id) == []
    mock_connect.assert_not_called()


def test_view_notes_by_label_search_escapes_wildcards():
    conn, cursor = make_fake_conn()
    with patch("todo.get_db_connection", return_value=conn):
        todo.view_notes_by_label(7, 3, search="50%_")

    sql, params = cursor.execute.call_args[0]
    assert "LIKE %s" in sql
    assert params[-1] == "%50\\%\\_%"


def test_view_notes_by_label_limit_and_offset():
    conn, cursor = make_fake_conn()
    with patch("todo.get_db_connection", return_value=conn):
        todo.view_notes_by_label(7, 3, limit=10, offset=20)

    sql, params = cursor.execute.call_args[0]
    assert "LIMIT %s OFFSET %s" in sql
    assert params[-2:] == (10, 20)


def test_view_notes_by_label_negative_offset_is_clamped():
    conn, cursor = make_fake_conn()
    with patch("todo.get_db_connection", return_value=conn):
        todo.view_notes_by_label(7, 3, limit=10, offset=-5)

    _, params = cursor.execute.call_args[0]
    assert params[-1] == 0


def test_view_notes_by_label_closes_connection_on_error():
    conn, cursor = make_fake_conn()
    cursor.execute.side_effect = RuntimeError("boom")
    with patch("todo.get_db_connection", return_value=conn):
        with pytest.raises(RuntimeError):
            todo.view_notes_by_label(7, 3)
    conn.close.assert_called_once()


# ------------------------------------------------------------
# app.selected_label
# ------------------------------------------------------------
@pytest.mark.parametrize("query", ["", "?label=", "?label=%20"])
def test_selected_label_none_when_no_label_picked(query):
    with honey_app.app.test_request_context("/notes" + query):
        with patch("todo.get_label") as mock_get:
            assert honey_app.selected_label(7) is None
    mock_get.assert_not_called()


def test_selected_label_looks_up_the_picked_label_for_this_user():
    with honey_app.app.test_request_context("/notes?label=3"):
        with patch("todo.get_label", return_value=FAMILY) as mock_get:
            assert honey_app.selected_label(7) == FAMILY
    mock_get.assert_called_once_with("3", 7)


# ------------------------------------------------------------
# Pages (home and notes), database mocked
# ------------------------------------------------------------
@pytest.fixture
def client(monkeypatch):
    # display_notes reads these env vars before it connects
    for key in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        monkeypatch.setenv(key, "x")
    monkeypatch.setenv("DB_PORT", "3306")
    honey_app.app.config.update(TESTING=True, SECRET_KEY="test-secret-key")
    with honey_app.app.test_client() as test_client:
        with test_client.session_transaction() as session:
            session["user_id"] = 7
        yield test_client


def load(client, path, active=None, filtered=(), unfiltered=(), labels=LABELS):
    """
    Load a page with the database mocked out.
    active     = what get_label returns (None means "All labels")
    filtered   = what view_notes_by_label returns
    unfiltered = the user's full list of notes
    """
    unfiltered = list(unfiltered)
    home_conn, _ = make_fake_conn(fetchall=unfiltered, fetchone={"total": len(unfiltered)})
    patches = {
        "newest": patch(
            "app.view_notes_newest",
            return_value=unfiltered,
        ),
        "connect": patch("app.pymysql.connect", return_value=home_conn),
        "daily": patch("app.get_daily_note", return_value=None),
        "get_label": patch("todo.get_label", return_value=active),
        "by_label": patch("todo.view_notes_by_label", return_value=list(filtered)),
        "get_labels": patch("todo.get_labels", return_value=labels),
        "labels_for_notes": patch("todo.get_labels_for_notes", return_value={}),
        "edited_times": patch("todo.get_edited_times", return_value={}),
        "streak": patch("todo.get_writing_streak", return_value=0),
    }
    with ExitStack() as stack:
        mocks = {name: stack.enter_context(p) for name, p in patches.items()}
        response = client.get(path)
    return response, mocks


PAGES = ["/", "/notes"]


@pytest.mark.parametrize("path", PAGES)
def test_filter_shows_only_notes_with_that_label(client, path):
    response, mocks = load(
        client, f"{path}?label=3", active=FAMILY,
        filtered=[FAMILY_NOTE], unfiltered=[FAMILY_NOTE, WORK_NOTE],
    )
    body = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "family note" in body
    assert "work note" not in body
    mocks["by_label"].assert_called_once_with(7, 3, search="", limit=11, offset=0)
    mocks["newest"].assert_not_called()


@pytest.mark.parametrize("path", PAGES)
def test_no_filter_shows_all_notes(client, path):
    response, mocks = load(client, path, unfiltered=[FAMILY_NOTE, WORK_NOTE])
    body = response.get_data(as_text=True)

    assert "family note" in body
    assert "work note" in body
    mocks["by_label"].assert_not_called()


@pytest.mark.parametrize("path", PAGES)
def test_unknown_or_other_users_label_falls_back_to_all_notes(client, path):
    response, mocks = load(
        client, f"{path}?label=999", active=None, unfiltered=[FAMILY_NOTE, WORK_NOTE]
    )
    body = response.get_data(as_text=True)
