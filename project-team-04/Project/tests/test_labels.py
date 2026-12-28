"""Tests for user-owned labels and their note-form and display behavior."""
import os
import sys
from datetime import datetime
from unittest.mock import MagicMock

import pytest

SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import app as honey_app
import todo

TEST_USER_ID = 42
LABELS = [{"id": 3, "name": "calm"}, {"id": 7, "name": "family"}]


def make_connection(fetchone=None, fetchall=None, lastrowid=11):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = fetchone
    cursor.fetchall.return_value = fetchall or []
    cursor.lastrowid = lastrowid
    return connection, cursor


@pytest.fixture
def client(monkeypatch):
    connection, cursor = make_connection()
    cursor.fetchone.return_value = {"total": 0}
    monkeypatch.setattr(honey_app.pymysql, "connect", lambda **kwargs: connection)
    monkeypatch.setattr(honey_app, "view_notes_newest", MagicMock(return_value=[]))
    monkeypatch.setattr(honey_app.todo, "get_daily_note", MagicMock(return_value=None))
    monkeypatch.setattr(honey_app.todo, "get_latest_note", MagicMock(return_value=None))
    monkeypatch.setattr(honey_app.todo, "get_labels", MagicMock(return_value=LABELS))
    monkeypatch.setattr(honey_app.todo, "get_labels_for_notes", MagicMock(return_value={}))
    monkeypatch.setattr(honey_app.todo, "get_edited_times", MagicMock(return_value={}))
    monkeypatch.setattr(honey_app.todo, "get_writing_streak", MagicMock(return_value=0))
    monkeypatch.setitem(honey_app.app.config, "TESTING", True)
    monkeypatch.setitem(honey_app.app.config, "SECRET_KEY", "test-secret")

    with honey_app.app.test_client() as test_client:
        with test_client.session_transaction() as flask_session:
            flask_session["user_id"] = TEST_USER_ID
        yield test_client


# ==================
# MOCKED UNIT TESTS
# ==================
@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("", "Give your label a name first!"),
        ("   ", "Give your label a name first!"),
        ("x" * 51, "Label names can be at most 50 characters."),
    ],
)
def test_add_label_rejects_invalid_name_without_database(monkeypatch, name, message):
    get_connection = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_connection)

    assert todo.add_label(name, TEST_USER_ID) == (None, message)
    get_connection.assert_not_called()


def test_add_label_trims_name_and_returns_new_id(monkeypatch):
    connection, cursor = make_connection(lastrowid=19)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.add_label("  joy  ", TEST_USER_ID) == (19, "Label added")

    assert cursor.execute.call_args_list[0].args[1] == (TEST_USER_ID, "joy")
    assert cursor.execute.call_args_list[1].args[1] == (TEST_USER_ID, "joy")
    connection.commit.assert_called_once_with()
    connection.close.assert_called_once_with()


def test_add_label_rejects_case_insensitive_duplicate(monkeypatch):
    connection, cursor = make_connection(fetchone={"id": 5})
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.add_label("JOY", TEST_USER_ID) == (
        None,
        'You already have a label called "JOY".',
    )

    assert cursor.execute.call_count == 1
    assert "LOWER(name) = LOWER(%s)" in cursor.execute.call_args.args[0]
    connection.close.assert_called_once_with()


def test_get_labels_limits_query_to_user_and_returns_rows(monkeypatch):
    rows = [{"id": 3, "name": "calm"}, {"id": 7, "name": "family"}]
    connection, cursor = make_connection(fetchall=rows)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.get_labels(TEST_USER_ID) == rows

    assert "WHERE user_id = %s" in cursor.execute.call_args.args[0]
    assert cursor.execute.call_args.args[1] == (TEST_USER_ID,)
    connection.close.assert_called_once_with()


def test_get_labels_for_notes_groups_rows_and_filters_by_user(monkeypatch):
    rows = [
        {"note_id": 10, "id": 3, "name": "calm"},
        {"note_id": 10, "id": 7, "name": "family"},
        {"note_id": 12, "id": 3, "name": "calm"},
    ]
    connection, cursor = make_connection(fetchall=rows)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.get_labels_for_notes([10, 12], TEST_USER_ID) == {
        10: [{"id": 3, "name": "calm"}, {"id": 7, "name": "family"}],
        12: [{"id": 3, "name": "calm"}],
    }

    query, params = cursor.execute.call_args.args
    assert "l.user_id = %s" in query
    assert params == (TEST_USER_ID, 10, 12)
    connection.close.assert_called_once_with()


def test_get_labels_for_notes_skips_database_for_empty_ids(monkeypatch):
    get_connection = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_connection)

    assert todo.get_labels_for_notes([], TEST_USER_ID) == {}
    get_connection.assert_not_called()


def test_add_note_attaches_only_selected_users_labels(monkeypatch):
    connection, cursor = make_connection(lastrowid=23)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.add_note("Good memory", TEST_USER_ID, label_ids=["3", "7"]) == (
        "Note added successfully"
    )

    insert_query, insert_params = cursor.execute.call_args_list[-1].args
    assert "INSERT INTO note_labels" in insert_query
    assert "WHERE user_id = %s" in insert_query
    assert insert_params == (23, TEST_USER_ID, 3, 7)
    connection.commit.assert_called_once_with()


def test_delete_label_removes_links_but_not_notes(monkeypatch):
    connection, cursor = make_connection(fetchone={"id": 3})
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.delete_label(3, TEST_USER_ID) == "Label deleted"

    statements = [call.args[0] for call in cursor.execute.call_args_list]
    assert "DELETE FROM note_labels WHERE label_id = %s" in statements
    assert any("DELETE FROM labels WHERE id = %s AND user_id = %s" in query for query in statements)
    assert all("DELETE FROM notes" not in query for query in statements)
    connection.commit.assert_called_once_with()
    connection.close.assert_called_once_with()


def test_delete_label_does_not_remove_another_users_label(monkeypatch):
    connection, cursor = make_connection(fetchone=None)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.delete_label(3, TEST_USER_ID) == "That label doesn't exist."
    assert cursor.execute.call_count == 1
    connection.commit.assert_not_called()


def test_update_note_with_empty_label_list_clears_old_links(monkeypatch):
    connection, cursor = make_connection(fetchone={"id": 10})
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.update_note(10, "Updated note", TEST_USER_ID, label_ids=[]) == (
        "Note updated successfully"
    )

    statements = [call.args[0] for call in cursor.execute.call_args_list]
    assert any("UPDATE notes SET content" in query for query in statements)
    assert "DELETE FROM note_labels WHERE note_id = %s" in statements
    assert not any("INSERT INTO note_labels" in query for query in statements)
    connection.commit.assert_called_once_with()


# ======================
# FLASK ROUTE AND UI TESTS
# ======================
def test_labels_page_lists_only_the_current_users_labels(client, monkeypatch):
    response = client.get("/labels")

    assert response.status_code == 200
    assert b"calm" in response.data
    assert b"family" in response.data
    honey_app.todo.get_labels.assert_called_once_with(TEST_USER_ID)


def test_labels_page_redirects_logged_out_user_to_login(client):
    with client.session_transaction() as flask_session:
        flask_session.clear()

    response = client.get("/labels")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_create_label_route_passes_name_and_user_then_shows_message(client, monkeypatch):
    monkeypatch.setattr(
        honey_app.todo, "add_label", MagicMock(return_value=(13, "Label added"))
    )

    response = client.post("/labels", data={"name": "joy"}, follow_redirects=True)

    assert response.status_code == 200
    assert b"Label added" in response.data
    honey_app.todo.add_label.assert_called_once_with("joy", TEST_USER_ID)


def test_delete_label_route_is_post_only_and_uses_current_user(client, monkeypatch):
    delete_label = MagicMock(return_value="Label deleted")
    monkeypatch.setattr(honey_app.todo, "delete_label", delete_label)

    response = client.get("/labels/3/delete")
    assert response.status_code == 405
    delete_label.assert_not_called()

    response = client.post("/labels/3/delete")
    assert response.status_code == 302
    delete_label.assert_called_once_with(3, TEST_USER_ID)


def test_create_note_route_passes_selected_label_ids(client, monkeypatch):
    add_note = MagicMock(return_value="Note added successfully")
    monkeypatch.setattr(honey_app, "add_note", add_note)

    response = client.post(
        "/notes", data={"content": "Good memory", "label_ids": ["3", "7"]}
    )

    assert response.status_code == 302
    add_note.assert_called_once_with(
        "Good memory", TEST_USER_ID, label_ids=["3", "7"]
    )


def test_edit_note_form_preselects_existing_label(client, monkeypatch):
    note = {"id": 10, "content": "Good memory", "created_at": None}
    monkeypatch.setattr(honey_app.todo, "get_note", lambda note_id, user_id: note)
    monkeypatch.setattr(
        honey_app.todo,
        "get_labels_for_notes",
        lambda note_ids, user_id: {10: [{"id": 7, "name": "family"}]},
    )

    response = client.get("/edit-note/10")

    assert response.status_code == 200
    assert b'value="7"' in response.data
    assert b'checked' in response.data


def test_edit_note_route_passes_replacement_label_ids(client, monkeypatch):
    update_note = MagicMock(return_value="Note updated successfully")
    monkeypatch.setattr(honey_app.todo, "update_note", update_note)

    response = client.post(
        "/edit-note/10",
        data={"content": "Updated memory", "label_ids": ["3", "7"]},
    )

    assert response.status_code == 302
    update_note.assert_called_once_with(
        10, "Updated memory", TEST_USER_ID, label_ids=["3", "7"]
    )


def test_home_page_shows_labels_on_notes_and_featured_note(client, monkeypatch):
    connection, cursor = make_connection(
        fetchall=[
            {"id": 10, "content": "Card note", "created_at": datetime(2026, 11, 27, 9)}
        ]
    )
    cursor.fetchone.return_value = {"total": 1}
    monkeypatch.setattr(honey_app.pymysql, "connect", lambda **kwargs: connection)
    monkeypatch.setattr(
        honey_app,
        "get_daily_note",
        lambda user_id: {
            "id": 11,
            "content": "Featured note",
            "created_at": datetime(2026, 11, 26, 9),
        },
    )
    monkeypatch.setattr(
        honey_app.todo,
        "get_labels_for_notes",
        lambda note_ids, user_id: {
            10: [{"id": 3, "name": "calm"}],
            11: [{"id": 7, "name": "family"}],
        },
    )

    response = client.get("/")

    assert response.status_code == 200
    assert b"Card note" in response.data
    assert b"Featured note" in response.data
    assert b"calm" in response.data
    assert b"family" in response.data
