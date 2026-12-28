import os
import sys
from datetime import datetime
from unittest.mock import MagicMock

import pytest

SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import src.app as honey_app

TEST_USER_ID = 7
OTHER_USER_ID = 99


@pytest.fixture
def client(monkeypatch):
    for key in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        monkeypatch.setenv(key, "x")
    monkeypatch.setenv("DB_PORT", "3306")

    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = []
    cursor.fetchone.return_value = {"total": 0}

    monkeypatch.setattr(honey_app.pymysql, "connect", lambda **kwargs: connection)
    monkeypatch.setattr(honey_app, "view_notes_newest", MagicMock(return_value=[]))
    monkeypatch.setattr(honey_app, "get_daily_note", MagicMock(return_value=None))
    monkeypatch.setattr(honey_app.todo, "get_labels", MagicMock(return_value=[]))
    monkeypatch.setattr(honey_app.todo, "get_labels_for_notes", MagicMock(return_value={}))
    monkeypatch.setattr(honey_app.todo, "get_edited_times", MagicMock(return_value={}))
    monkeypatch.setattr(honey_app.todo, "get_writing_streak", MagicMock(return_value=0))

    honey_app.app.config.update(TESTING=True, SECRET_KEY="test-secret")
    with honey_app.app.test_client() as test_client:
        with test_client.session_transaction() as sess:
            sess["user_id"] = TEST_USER_ID
        yield test_client


def flashes(client):
    with client.session_transaction() as sess:
        return list(sess.get("_flashes", []))


def test_delete_note_from_notes_page_removes_note_and_flashes_success(client, monkeypatch):
    notes_db = [
        {"id": 10, "content": "Note to delete", "created_at": datetime(2026, 11, 1, 9, 0)},
        {"id": 11, "content": "Remaining note", "created_at": datetime(2026, 11, 2, 9, 0)},
    ]

    def fake_delete(note_id, user_id, confirmed=False):
        assert confirmed is True
        assert user_id == TEST_USER_ID
        notes_db[:] = [n for n in notes_db if n["id"] != note_id]
        return "Note deleted successfully"

    monkeypatch.setattr(honey_app.todo, "delete_note", fake_delete)
    monkeypatch.setattr(honey_app, "view_notes_newest", lambda *args, **kwargs: list(notes_db))

    # Delete note 10 via POST
    response = client.post("/delete-note/10")
    assert response.status_code == 302
    assert ("success", "Note removed from your jar!") in flashes(client)

    # Reload /notes and verify note 10 is gone while note 11 remains
    notes_page = client.get("/notes")
    html = notes_page.get_data(as_text=True)
    assert "Note to delete" not in html
    assert "Remaining note" in html


def test_deleting_last_note_shows_empty_state_on_notes_page(client, monkeypatch):
    notes_db = [
        {"id": 10, "content": "Only note", "created_at": datetime(2026, 11, 1, 9, 0)},
    ]

    def fake_delete(note_id, user_id, confirmed=False):
        notes_db.clear()
        return "Note deleted successfully"

    monkeypatch.setattr(honey_app.todo, "delete_note", fake_delete)
    monkeypatch.setattr(honey_app, "view_notes_newest", lambda *args, **kwargs: list(notes_db))

    client.post("/delete-note/10")

    notes_page = client.get("/notes")
    html = notes_page.get_data(as_text=True)
    assert "<h3>Nothing here yet</h3>" in html
    assert 'class="note-card' not in html


def test_cannot_delete_another_users_note(client, monkeypatch):
    def fake_delete(note_id, user_id, confirmed=False):
        # Simulate note belonging to OTHER_USER_ID not matching TEST_USER_ID
        if user_id != OTHER_USER_ID:
            return "Error: Note does not exist"
        return "Note deleted successfully"

    monkeypatch.setattr(honey_app.todo, "delete_note", fake_delete)

    response = client.post("/delete-note/42")
    assert response.status_code == 302
    messages = [msg for _, msg in flashes(client)]
    assert "Note removed from your jar!" not in messages
    assert "Error: Note does not exist" in messages


def test_delete_note_route_rejects_get_requests(client, monkeypatch):
    delete_mock = MagicMock()
    monkeypatch.setattr(honey_app.todo, "delete_note", delete_mock)

    response = client.get("/delete-note/10")
    assert response.status_code == 405
    delete_mock.assert_not_called()


def test_delete_note_requires_logged_in_user(client, monkeypatch):
    delete_mock = MagicMock()
    monkeypatch.setattr(honey_app.todo, "delete_note", delete_mock)

    with client.session_transaction() as sess:
        sess.clear()

    response = client.post("/delete-note/10")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    delete_mock.assert_not_called()