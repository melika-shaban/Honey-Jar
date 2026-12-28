"""Tester tests for the filling jar visual (issue 31)."""
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import app as honey_app  # noqa: E402

TEST_USER_ID = 41
OTHER_USER_ID = 42


def make_notes(count):
    return [
        {
            "id": note_id,
            "content": f"note {note_id}",
            "created_at": datetime(2026, 1, 1) + timedelta(days=note_id),
        }
        for note_id in range(1, count + 1)
    ]


@pytest.fixture
def jar_database(monkeypatch):
    for name, value in {
        "DB_HOST": "test-host",
        "DB_PORT": "3306",
        "DB_NAME": "test-db",
        "DB_USER": "test-user",
        "DB_PASSWORD": "test-password",
    }.items():
        monkeypatch.setenv(name, value)

    state = {
        "notes_by_user": {
            TEST_USER_ID: [],
            OTHER_USER_ID: make_notes(15),
        },
        "queries": [],
    }
    fake_connection = MagicMock()
    cursor = fake_connection.cursor.return_value.__enter__.return_value

    def execute(query, params=()):
        state["queries"].append((query, params))

    def fetchone():
        user_id = state["queries"][-1][1][0]
        return {"total": len(state["notes_by_user"].get(user_id, []))}

    def fetchall():
        query, params = state["queries"][-1]
        notes = state["notes_by_user"].get(params[0], [])
        return notes[:params[1]] if "LIMIT %s" in query else notes

    cursor.execute.side_effect = execute
    cursor.fetchone.side_effect = fetchone
    cursor.fetchall.side_effect = fetchall
    monkeypatch.setattr(honey_app.pymysql, "connect", lambda **kwargs: fake_connection)
    monkeypatch.setattr(honey_app, "get_daily_note", lambda user_id: None)
    monkeypatch.setattr(honey_app.todo, "get_labels_for_notes", lambda note_ids, user_id: {})
    monkeypatch.setattr(honey_app.todo, "get_labels", lambda user_id: [])
    monkeypatch.setattr(honey_app.todo, "get_writing_streak", lambda user_id: 0)
    monkeypatch.setattr(honey_app.todo, "get_edited_times", lambda note_ids, user_id: {})
    monkeypatch.setitem(honey_app.app.config, "TESTING", True)
    monkeypatch.setitem(honey_app.app.config, "SECRET_KEY", "test-secret")
    return state


@pytest.fixture
def client(jar_database):
    with honey_app.app.test_client() as test_client:
        with test_client.session_transaction() as session:
            session["user_id"] = TEST_USER_ID
        yield test_client


def rendered_fill(response):
    html = response.get_data(as_text=True)
    match = re.search(r'<div class="jar-honey" style="--fill: ([0-9.]+)%;">', html)
    assert match, "the rendered page should include the honey fill level"
    return float(match.group(1)), html


@pytest.mark.parametrize(
    ("note_count", "expected_fill", "expected_message"),
    [
        (0, 0.0, "30 more notes until your jar is completely full."),
        (1, 3.3, "29 more notes until your jar is completely full."),
        (2, 6.7, "28 more notes until your jar is completely full."),
        (15, 50.0, "15 more notes until your jar is completely full."),
        (29, 96.7, "1 more note until your jar is completely full."),
        (30, 100.0, "You've filled all 30 spots in your jar (30 notes total)."),
        (45, 100.0, "You've filled all 30 spots in your jar (45 notes total)."),
    ],
)
def test_home_jar_fill_matches_note_count(
    client, jar_database, note_count, expected_fill, expected_message
):
    jar_database["notes_by_user"][TEST_USER_ID] = make_notes(note_count)

    response = client.get("/")

    fill, html = rendered_fill(response)
    assert fill == expected_fill
    assert expected_message in html
    accessible_label = re.search(
        r'<div class="honey-jar" role="img" aria-label="([^"]+)"', html
    )
    assert accessible_label
    assert f"{int(expected_fill)}% full" in accessible_label.group(1)


def test_home_jar_counts_only_the_logged_in_users_notes(client, jar_database):
    jar_database["notes_by_user"][TEST_USER_ID] = make_notes(1)

    response = client.get("/")

    fill, _ = rendered_fill(response)
    assert fill == 3.3
    count_query, count_params = jar_database["queries"][-2]
    assert "COUNT(*)" in count_query
    assert "WHERE user_id = %s" in count_query
    assert count_params == (TEST_USER_ID,)

    with client.session_transaction() as session:
        session["user_id"] = OTHER_USER_ID

    response = client.get("/")

    fill, _ = rendered_fill(response)
    assert fill == 50.0
    assert jar_database["queries"][-2][1] == (OTHER_USER_ID,)


def test_home_jar_fill_updates_after_adding_and_deleting_a_note(client, jar_database, monkeypatch):
    jar_database["notes_by_user"][TEST_USER_ID] = make_notes(5)

    def add_note(content, user_id, label_ids=None):
        notes = jar_database["notes_by_user"][user_id]
        notes.append(
            {
                "id": len(notes) + 1,
                "content": content,
                "created_at": datetime(2026, 2, 1),
            }
        )
        return "Note added successfully"

    def delete_note(note_id, user_id, confirmed=False):
        assert confirmed
        jar_database["notes_by_user"][user_id] = [
            note for note in jar_database["notes_by_user"][user_id] if note["id"] != note_id
        ]
        return "Note deleted successfully"

    monkeypatch.setattr(honey_app, "add_note", add_note)
    monkeypatch.setattr(honey_app.todo, "delete_note", delete_note)

    initial_fill, _ = rendered_fill(client.get("/"))
    assert initial_fill == 16.7

    response = client.post("/notes", data={"content": "One more happy memory"})
    assert response.status_code == 302
    added_fill, _ = rendered_fill(client.get("/"))
    assert added_fill == 20.0

    response = client.post("/delete-note/6")
    assert response.status_code == 302
    deleted_fill, _ = rendered_fill(client.get("/"))
    assert deleted_fill == 16.7
