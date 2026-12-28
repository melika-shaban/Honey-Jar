"""Tester tests for the friendly success messages (issue 34), from the acceptance criteria."""
import os
import sys
from unittest.mock import MagicMock

import pytest

SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import app as honey_app

USER_ID = 7


@pytest.fixture
def client(monkeypatch):
    honey_app.app.config.update(TESTING=True, SECRET_KEY="test-secret")
    test_client = honey_app.app.test_client()
    with test_client.session_transaction() as sess:
        sess["user_id"] = USER_ID
    return test_client


def flashes(client):
    with client.session_transaction() as sess:
        return list(sess.get("_flashes", []))


def test_saving_a_note_shows_added_to_your_jar(client, monkeypatch):
    monkeypatch.setattr(honey_app, "add_note", MagicMock(return_value="Note added successfully"))

    client.post("/notes", data={"content": "Sunny walk"})

    assert ("success", "Added to your jar!") in flashes(client)


def test_editing_a_note_shows_note_updated(client, monkeypatch):
    monkeypatch.setattr(
        honey_app.todo, "update_note", MagicMock(return_value="Note updated successfully")
    )

    client.post("/edit-note/3", data={"content": "Better text"})

    assert ("success", "Note updated!") in flashes(client)


def test_deleting_a_note_shows_note_removed(client, monkeypatch):
    monkeypatch.setattr(
        honey_app.todo, "delete_note", MagicMock(return_value="Note deleted successfully")
    )

    client.post("/delete-note/3")

    assert ("success", "Note removed from your jar!") in flashes(client)


def test_failed_add_does_not_show_success_message(client, monkeypatch):
    monkeypatch.setattr(honey_app, "add_note", MagicMock(return_value="Write something sweet first!"))

    client.post("/notes", data={"content": ""})

    messages = [message for _, message in flashes(client)]
    assert "Added to your jar!" not in messages
    assert "Write something sweet first!" in messages


def test_failed_edit_does_not_show_success_message(client, monkeypatch):
    monkeypatch.setattr(
        honey_app.todo, "update_note", MagicMock(return_value="That note doesn't exist.")
    )

    client.post("/edit-note/999", data={"content": "text"})

    messages = [message for _, message in flashes(client)]
    assert "Note updated!" not in messages


def test_failed_delete_does_not_show_success_message(client, monkeypatch):
    monkeypatch.setattr(
        honey_app.todo, "delete_note", MagicMock(return_value="Error: Note does not exist")
    )

    client.post("/delete-note/999")

    messages = [message for _, message in flashes(client)]
    assert "Note removed from your jar!" not in messages