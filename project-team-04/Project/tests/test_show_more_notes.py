"""Tests for loading notes in batches of ten."""
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest.mock import MagicMock

import pytest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import app as honey_app  # noqa: E402
import todo  # noqa: E402

TEST_USER_ID = 71


def make_notes(count):
    return [
        (
            note_id,
            f"note {note_id}",
            datetime(2026, 1, 1) + timedelta(days=note_id),
        )
        for note_id in range(count, 0, -1)
    ]


@pytest.fixture
def notes_page(monkeypatch):
    state = {
        "notes_by_user": {
            TEST_USER_ID: [],
        },
        "calls": [],
        "searches": [],
        "home_queries": [],
    }

    def view_notes_newest(user_id, limit=None, search_term=None, label_name=None):
        state["calls"].append((user_id, limit))
        state["searches"].append(search_term)
        notes = [
            {"id": note_id, "content": content, "created_at": created_at}
            for note_id, content, created_at in state["notes_by_user"].get(user_id, [])
        ]
        return notes if limit is None else notes[:limit]

    home_connection = MagicMock()
    home_cursor = home_connection.cursor.return_value.__enter__.return_value

    def execute_home(query, params=()):
        state["home_queries"].append((query, params))

    def fetchone_home():
        query, params = state["home_queries"][-1]
        assert "COUNT(*)" in query
        return {"total": len(state["notes_by_user"].get(params[0], []))}

    def fetchall_home():
        query, params = state["home_queries"][-1]
        notes = state["notes_by_user"].get(params[0], [])
        if "LIMIT %s" in query:
            notes = notes[:params[1]]
        return [
            {"id": note_id, "content": content, "created_at": created_at}
            for note_id, content, created_at in notes
        ]

    home_cursor.execute.side_effect = execute_home
    home_cursor.fetchone.side_effect = fetchone_home
    home_cursor.fetchall.side_effect = fetchall_home
    for name in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        monkeypatch.setenv(name, "test")
    monkeypatch.setenv("DB_PORT", "3306")
    monkeypatch.setattr(honey_app.pymysql, "connect", lambda **kwargs: home_connection)
    monkeypatch.setattr(honey_app, "view_notes_newest", view_notes_newest)
    monkeypatch.setattr(honey_app, "get_daily_note", lambda user_id: None)
    monkeypatch.setattr(honey_app.todo, "get_labels_for_notes", lambda note_ids, user_id: {})
    monkeypatch.setattr(honey_app.todo, "get_edited_times", lambda note_ids, user_id: {})
    monkeypatch.setattr(honey_app.todo, "get_labels", lambda user_id: [])
    monkeypatch.setattr(honey_app.todo, "get_writing_streak", lambda user_id: 0)
    monkeypatch.setitem(honey_app.app.config, "TESTING", True)
    monkeypatch.setitem(honey_app.app.config, "SECRET_KEY", "test-secret")

    with honey_app.app.test_client() as client:
        with client.session_transaction() as session:
            session["user_id"] = TEST_USER_ID
        yield client, state


def test_home_page_shows_ten_notes_then_the_next_batch(notes_page):
    client, state = notes_page
    state["notes_by_user"][TEST_USER_ID] = make_notes(25)

    response = client.get("/?search=beach&label=family")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert html.count('<article class="note-card">') == 10
    assert '<p class="note-content">note 25</p>' in html
    assert '<p class="note-content">note 16</p>' in html
    assert '<p class="note-content">note 15</p>' not in html
    assert 'style="--fill: 83.3%;"' in html
    assert "5 more notes until your jar is completely full." in html
    href = re.search(
        r'<a class="button button-dark" href="([^"]+)">Show more</a>',
        html,
    )
    assert href
    query = parse_qs(urlsplit(href.group(1).replace("&amp;", "&")).query)
    assert query == {
        "search": ["beach"],
        "label": ["family"],
        "limit": ["20"],
    }

    response = client.get("/?search=beach&label=family&limit=20")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert html.count('<article class="note-card">') == 20
    assert '<p class="note-content">note 6</p>' in html
    assert '<p class="note-content">note 5</p>' not in html
    assert 'style="--fill: 83.3%;"' in html
    href = re.search(
        r'<a class="button button-dark" href="([^"]+)">Show more</a>',
        html,
    )
    assert href
    query = parse_qs(urlsplit(href.group(1).replace("&amp;", "&")).query)
    assert query["limit"] == ["30"]
    assert query["search"] == ["beach"]
    assert query["label"] == ["family"]


def test_home_page_hides_show_more_with_ten_notes_and_keeps_full_jar_count(notes_page):
    client, state = notes_page
    state["notes_by_user"][TEST_USER_ID] = make_notes(10)

    response = client.get("/")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert html.count('<article class="note-card">') == 10
    assert "Show more" not in html
    assert 'style="--fill: 33.3%;"' in html


def test_notes_page_shows_newest_ten_and_show_more_when_more_exist(notes_page):
    client, state = notes_page
    state["notes_by_user"][TEST_USER_ID] = make_notes(15)

    response = client.get("/notes")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert html.count('<article class="note-card edit-card">') == 10
    visible_note_ids = [15, 14, 13, 12, 11, 10, 9, 8, 7, 6]
    positions = [
        html.index(f'<p class="note-content">note {note_id}</p>')
        for note_id in visible_note_ids
    ]
    assert positions == sorted(positions)
    assert '<p class="note-content">note 5</p>' not in html
    assert 'href="/notes?limit=20"' in html
    assert "Show more" in html
    assert state["calls"][-1] == (TEST_USER_ID, 11)
    assert state["searches"][-1] is None


def test_show_more_displays_the_next_ten_in_newest_first_order(notes_page):
    client, state = notes_page
    state["notes_by_user"][TEST_USER_ID] = make_notes(25)

    response = client.get("/notes?search=beach&label=family&limit=20")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert html.count('<article class="note-card edit-card">') == 20
    visible_note_ids = list(range(25, 5, -1))
    positions = [
        html.index(f'<p class="note-content">note {note_id}</p>')
        for note_id in visible_note_ids
    ]
    assert positions == sorted(positions)
    assert '<p class="note-content">note 5</p>' not in html
    assert state["calls"][-1] == (TEST_USER_ID, 21)
    assert state["searches"][-1] == "beach"

    match = re.search(
        r'<a class="button button-dark" href="([^"]+)">Show more</a>',
        html,
    )
    assert match
    href = match.group(1)
    query = parse_qs(urlsplit(href.replace("&amp;", "&")).query)
    assert query == {
        "search": ["beach"],
        "label": ["family"],
        "limit": ["30"],
    }

@pytest.mark.parametrize("note_count", [0, 10])
def test_notes_page_hides_show_more_with_ten_or_fewer(notes_page, note_count):
    client, state = notes_page
    state["notes_by_user"][TEST_USER_ID] = make_notes(note_count)

    response = client.get("/notes")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Show more" not in html
    assert html.count('<article class="note-card edit-card">') == note_count


def test_view_notes_newest_adds_limit_to_database_query(monkeypatch):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    todo.view_notes_newest(TEST_USER_ID, limit=11)

    query, params = cursor.execute.call_args.args
    assert "WHERE user_id = %s" in query
    assert "ORDER BY created_at DESC, content ASC, id ASC" in query
    assert query.endswith("LIMIT %s")
    assert params == (TEST_USER_ID, 11)

def test_notes_display_limit_invalid_cases():
    with honey_app.app.test_request_context("?limit=abc"):
        assert honey_app.notes_display_limit() == 10
    with honey_app.app.test_request_context("?limit=0"):
        assert honey_app.notes_display_limit() == 10
    with honey_app.app.test_request_context("?limit=-5"):
        assert honey_app.notes_display_limit() == 10
    with honey_app.app.test_request_context("?limit=15"):
        assert honey_app.notes_display_limit() == 20
    with honey_app.app.test_request_context("?limit=13"):
        assert honey_app.notes_display_limit() == 20
    with honey_app.app.test_request_context("\n"):
        assert honey_app.notes_display_limit() == 10
        
def test_next_notes_url_returns_none_when_show_more_false():
    with honey_app.app.test_request_context("/notes?limit=10"):
        url = honey_app.next_notes_url("notes", display_limit=10, show_more=False)
        assert url is None

def test_notes_page_hides_show_more_when_all_notes_displayed(notes_page):
    client, state = notes_page
    # Exactly 20 notes exist, and user requests limit=20 (displaying all of them)
    state["notes_by_user"][TEST_USER_ID] = make_notes(20)

    response = client.get("/notes?limit=20")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert html.count('<article class="note-card edit-card">') == 20
    assert "Show more" not in html

def test_notes_page_handles_extremely_large_limit(notes_page):
    client, state = notes_page
    state["notes_by_user"][TEST_USER_ID] = make_notes(15)

    # Requesting an absurdly high limit
    response = client.get("/notes?limit=9999")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    # Should safely cap/fetch all available 15 notes without crashing
    assert html.count('<article class="note-card edit-card">') == 15
    assert "Show more" not in html