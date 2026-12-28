"""Tester tests for the honey jar layout (issue 24).

Tests are written from the layout behaviour:
  * Every page shares the base layout: the "honey jar" brand linking home,
    a primary nav with Home and Notes (the current page marked active),
    the viewport meta tag and the honey stylesheet.
  * The home page shows the intro heading, the "note from your jar" card,
    the "Open the jar" button and saved-note cards with Edit and Delete actions.
  * The notes page has an add-note form and lists saved notes with Edit and
    Delete actions. Both pages show an empty state when there are no notes.
  * Both note lists ask for confirmation before submitting a delete request.
  * Deleting a note (POST only) removes it and returns to the home page.
  * The edit page shows the note's current text in a form; saving returns
    to the notes page. A missing note sends the user back to the notes page.
  * The stylesheet is served and uses the honey colour palette.

Test names follow the pattern test_<page or route>_<what is being varied>.
"""
import os
import sys
from datetime import datetime
from unittest.mock import MagicMock

import pytest

# app.py imports "from todo import ...", so src/ has to be on the import path.
SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import app as honey_app  # noqa: E402
from todo import get_db_connection  # noqa: E402

needs_db = pytest.mark.skipif(
    os.environ.get("SE101_NO_DB"),
    reason="no database available in this environment",
)

# Every note written by the live-database tests starts with this, so cleanup
# only touches rows these tests created.
PREFIX = "test-honey-jar-layout-"
TEST_USER_ID = 1

# Both the home page and view_notes_newest() (used by /notes) give rows as dicts.
NOTE_ROWS = [
    {"id": 2, "content": "newest", "created_at": datetime(2026, 10, 5, 10, 0, 0)},
    {"id": 1, "content": "oldest", "created_at": datetime(2026, 10, 1, 10, 0, 0)},
]


# ==================
# MOCKED UNIT TESTS
# ==================
@pytest.fixture
def db_rows(monkeypatch):
    """Fake database connection for the home page; returns its cursor."""
    for name in ("DB_HOST", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        monkeypatch.setenv(name, "x")
    monkeypatch.setenv("DB_PORT", "3306")
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = NOTE_ROWS
    cursor.fetchone.return_value = {"total": len(NOTE_ROWS)}
    monkeypatch.setattr(honey_app.pymysql, "connect", lambda **kwargs: connection)
    return cursor


@pytest.fixture
def client(monkeypatch, db_rows):
    """Flask test client with every database function replaced by a mock."""
    monkeypatch.setattr(honey_app, "view_notes_newest", MagicMock(return_value=NOTE_ROWS))
    monkeypatch.setattr(honey_app, "add_note", MagicMock(return_value="Note added successfully"))
    monkeypatch.setattr(honey_app, "get_daily_note", MagicMock(return_value=None))
    monkeypatch.setattr(honey_app.todo, "get_labels_for_notes", MagicMock(return_value={}))
    monkeypatch.setattr(honey_app.todo, "get_edited_times", MagicMock(return_value={}))
    monkeypatch.setattr(honey_app.todo, "get_latest_note", MagicMock(return_value=None))
    monkeypatch.setattr(honey_app.todo, "get_writing_streak", MagicMock(return_value=0))
    monkeypatch.setattr(
        honey_app.todo, "delete_note", MagicMock(return_value="Note deleted successfully")
    )
    monkeypatch.setattr(
        honey_app.todo, "update_note", MagicMock(return_value="Note updated successfully")
    )
    monkeypatch.setattr(
        honey_app.todo,
        "get_note",
        MagicMock(return_value=dict(NOTE_ROWS[0])),
    )
    honey_app.app.config["TESTING"] = True
    honey_app.app.config["SECRET_KEY"] = "test-secret"
    with honey_app.app.test_client() as test_client:
        with test_client.session_transaction() as flask_session:
            flask_session["user_id"] = TEST_USER_ID
        yield test_client


@pytest.fixture
def flash_client(client, monkeypatch):
    """Client with a secret key set, so routes that call flash() can run.

    The missing key itself is checked by test_app_has_secret_key_for_flash.
    """
    monkeypatch.setitem(honey_app.app.config, "SECRET_KEY", "test-secret")
    return client


def page(client, path):
    response = client.get(path)
    assert response.status_code == 200
    return response.get_data(as_text=True)


# ---- shared layout ----

@pytest.mark.parametrize("path", ["/", "/notes", "/edit-note/2"])
def test_layout_shares_header_brand_and_navigation(client, path):
    html = page(client, path)

    assert '<header class="site-header">' in html
    assert '<a class="brand" href="/" aria-label="Honey Jar home">' in html
    assert "<span>honey jar</span>" in html
    assert '<nav class="site-nav" aria-label="Primary navigation">' in html
    assert '<a href="/" class=' in html
    assert '<a href="/notes" class=' in html


@pytest.mark.parametrize(
    "path, active, inactive",
    [
        ("/", "/", "/notes"),
        ("/open-jar", "/", "/notes"),
        ("/notes", "/notes", "/"),
    ],
)
def test_layout_nav_marks_current_page_active(client, path, active, inactive):
    html = page(client, path)

    assert f'<a href="{active}" class="active">' in html
    assert f'<a href="{inactive}" class="">' in html


@pytest.mark.parametrize("path", ["/", "/notes", "/edit-note/2"])
def test_layout_links_stylesheet_and_viewport(client, path):
    html = page(client, path)

    assert '<link rel="stylesheet" href="/static/css/style.css">' in html
    assert 'name="viewport" content="width=device-width, initial-scale=1.0"' in html
    assert "<main>" in html


@pytest.mark.parametrize(
    "path, title",
    [
        ("/", "Honey Jar · Your gratitude journal"),
        ("/notes", "Honey Notes · Write a note"),
        ("/edit-note/2", "Honey Notes · Edit note"),
    ],
)
def test_layout_sets_page_title(client, path, title):
    assert f"<title>{title}</title>" in page(client, path)


# ---- home page ----

def test_index_shows_intro_heading(client):
    html = page(client, "/")

    assert "Gratitude sweetens even the" in html
    assert '<span class="highlight">smallest moments.</span>' in html


def test_index_shows_open_jar_button(client):
    html = page(client, "/")

    assert '<form action="/open-jar" method="get" class="jar-form">' in html
    assert "<span>Open the jar</span>" in html


def test_index_lists_notes_as_cards_newest_first(client):
    html = page(client, "/")

    assert html.count('<article class="note-card">') == 2
    assert '<p class="note-content">newest</p>' in html
    assert '<p class="note-content">oldest</p>' in html
    assert html.index(">newest<") < html.index(">oldest<")
    assert (
        '<time class="note-timestamp" '
        'datetime="2026-10-05T10:00:00Z">2026-10-05 06:00:00</time>'
    ) in html


def test_index_each_note_has_edit_and_delete_actions(client):
    html = " ".join(page(client, "/").split())

    for note_id in (1, 2):
        assert f'<a href="/edit-note/{note_id}" class="button button-dark">Edit</a>' in html
        assert (
            f'<form action="/delete-note/{note_id}" method="POST" '
            'onsubmit="return confirm(\'Delete this note? This cannot be undone.\');">'
        ) in html
    assert html.count(">Delete</button>") == 2


def test_index_empty_shows_empty_state(client, db_rows):
    db_rows.fetchall.return_value = []
    db_rows.fetchone.return_value = {"total": 0}

    html = page(client, "/")

    assert "<h3>Nothing here yet</h3>" in html
    assert 'class="note-card"' not in html


def test_index_shows_featured_daily_note(client, monkeypatch):
    monkeypatch.setattr(
        honey_app,
        "get_daily_note",
        MagicMock(
            return_value={
                "id": 1,
                "content": "Warm tea",
                "created_at": datetime(2026, 10, 1, 4, 0, 0),
            }
        ),
    )

    html = page(client, "/")

    assert "A note from your jar" in html
    assert '<p class="featured-text">Warm tea</p>' in html
    assert (
        '<time class="featured-meta" '
        'datetime="2026-10-01T04:00:00Z">2026-10-01 00:00:00</time>'
    ) in html


def test_index_without_eligible_daily_note_shows_friendly_message(client, db_rows):
    db_rows.fetchall.return_value = []

    html = page(client, "/")

    assert "Your jar is still filling up. Come back tomorrow!" in html
    assert "(Placeholder)" not in html


def test_index_with_only_todays_notes_shows_friendly_daily_message(
    client, db_rows, monkeypatch
):
    db_rows.fetchall.return_value = [
        {
            "id": 3,
            "content": "A note from today",
            "created_at": datetime.now(),
        }
    ]
    monkeypatch.setattr(honey_app, "get_daily_note", MagicMock(return_value=None))

    html = page(client, "/")

    assert "A note from today" in html
    assert "Your jar is still filling up. Come back tomorrow!" in html
    assert "(Placeholder)" not in html


def test_index_escapes_note_content(client, db_rows):
    db_rows.fetchall.return_value = [
        {"id": 1, "content": "<script>alert(1)</script>", "created_at": datetime(2026, 10, 1)}
    ]

    html = page(client, "/")

    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


# ---- open the jar ----

def test_open_jar_shows_most_recent_note(client, monkeypatch):
    monkeypatch.setattr(
        honey_app.todo,
        "get_latest_note",
        MagicMock(return_value=(7, "Sunny walk", "2026-11-12 09:00:00")),
    )

    html = page(client, "/open-jar")

    assert "Most Recent Note" in html
    assert '<p class="jar-note-text">Sunny walk</p>' in html
    assert (
        '<time class="jar-note-meta" '
        'datetime="2026-11-12T09:00:00Z">2026-11-12 04:00:00</time>'
    ) in html


def test_open_jar_empty_shows_friendly_message(client):
    html = page(client, "/open-jar")

    assert "Your jar is still filling up. Come back tomorrow!" in html
    assert 'class="jar-note"' not in html


# ---- notes page ----

def test_notes_shows_add_note_form(client):
    html = page(client, "/notes")

    assert '<form method="POST" action="/notes" class="note-form">' in html
    assert '<label for="content" class="visually-hidden">New Gratitude Note</label>' in html
    assert 'name="content"' in html
    assert 'placeholder="Write something sweet..."' in html
    assert '<button type="submit" class="button button-dark">Save Note</button>' in html


def test_notes_lists_notes_as_cards_in_given_order(client):
    html = page(client, "/notes")

    assert html.count('<article class="note-card edit-card">') == 2
    assert html.index(">newest<") < html.index(">oldest<")
    assert (
        '<time class="note-timestamp" '
        'datetime="2026-10-05T10:00:00Z">2026-10-05 06:00:00</time>'
    ) in html


def test_utc_iso_filter_marks_naive_database_datetime_as_utc():
    stored_datetime = datetime(2026, 11, 28, 0, 21, 54)

    assert honey_app.app.jinja_env.filters["utc_iso"](stored_datetime) == (
        "2026-11-28T00:21:54Z"
    )


@pytest.mark.parametrize(
    ("stored_datetime", "expected_waterloo_time"),
    [
        (datetime(2026, 11, 28, 0, 21, 54), "2026-11-27 19:21:54"),
        (datetime(2026, 7, 1, 0, 21, 54), "2026-06-30 20:21:54"),
    ],
)
def test_waterloo_time_filter_converts_utc_with_daylight_saving(
    stored_datetime, expected_waterloo_time
):
    assert honey_app.app.jinja_env.filters["waterloo_time"](stored_datetime) == (
        expected_waterloo_time
    )


def test_notes_each_note_has_edit_and_delete_actions(client):
    html = " ".join(page(client, "/notes").split())

    for note_id in (1, 2):
        assert f'<a href="/edit-note/{note_id}" class="button button-dark">Edit</a>' in html
        assert (
            f'<form action="/delete-note/{note_id}" method="POST" '
            'onsubmit="return confirm(\'Delete this note? This cannot be undone.\');">'
        ) in html
    assert html.count(">Delete</button>") == 2


def test_notes_empty_list_shows_empty_state(client, monkeypatch):
    monkeypatch.setattr(honey_app, "view_notes_newest", MagicMock(return_value=[]))

    html = page(client, "/notes")

    assert "<h3>Nothing here yet</h3>" in html
    assert 'class="note-card' not in html


def test_notes_escapes_note_content(client, monkeypatch):
    monkeypatch.setattr(
        honey_app,
        "view_notes_newest",
        MagicMock(
            return_value=[
                {
                    "id": 1,
                    "content": "<script>alert(1)</script>",
                    "created_at": datetime(2026, 10, 1),
                }
            ]
        ),
    )

    html = page(client, "/notes")

    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_create_note_saves_and_redirects_to_notes(client):
    response = client.post("/notes", data={"content": "Sunny walk with friends"})

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/notes")
    honey_app.add_note.assert_called_once_with(
        "Sunny walk with friends", TEST_USER_ID, label_ids=[]
    )


def test_create_note_missing_field_passes_empty_content(client):
    response = client.post("/notes", data={})

    assert response.status_code == 302
    honey_app.add_note.assert_called_once_with("", TEST_USER_ID, label_ids=[])


# ---- delete ----

def test_delete_note_deletes_confirmed_and_redirects_home(client):
    response = client.post("/delete-note/2")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    honey_app.todo.delete_note.assert_called_once_with(
        note_id=2, user_id=TEST_USER_ID, confirmed=True
    )


def test_delete_note_get_is_not_allowed(client):
    response = client.get("/delete-note/2")

    assert response.status_code == 405
    honey_app.todo.delete_note.assert_not_called()


def test_delete_note_non_numeric_id_is_not_found(client):
    response = client.post("/delete-note/abc")

    assert response.status_code == 404
    honey_app.todo.delete_note.assert_not_called()


# ---- edit ----

def test_edit_note_page_prefills_current_text(client):
    html = page(client, "/edit-note/2")

    honey_app.todo.get_note.assert_called_once_with(2, TEST_USER_ID)
    assert "Edit your gratitude note" in html
    assert '<form method="POST"\n              action="/edit-note/2">' in html
    assert ">newest</textarea>" in html
    assert '<a href="/notes"\n                   class="button button-cancel">' in html
    assert "Save Changes" in html


def test_edit_note_page_escapes_note_content(client, monkeypatch):
    monkeypatch.setattr(
        honey_app.todo,
        "get_note",
        MagicMock(return_value={"id": 3, "content": "</textarea><b>x</b>", "created_at": None}),
    )

    html = page(client, "/edit-note/3")

    assert "</textarea><b>x</b>" not in html
    assert "&lt;/textarea&gt;" in html


def test_app_has_secret_key_for_flash(client):
    """The edit route calls flash(), which needs a secret key to work."""
    assert honey_app.app.secret_key


def test_edit_note_missing_redirects_to_notes(flash_client, monkeypatch):
    monkeypatch.setattr(honey_app.todo, "get_note", MagicMock(return_value=None))

    response = flash_client.get("/edit-note/99")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/notes")

def test_edit_note_save_updates_and_redirects_to_notes(flash_client):
    response = flash_client.post("/edit-note/2", data={"content": "even newer"})

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/notes")
    honey_app.todo.update_note.assert_called_once_with(
        2, "even newer", TEST_USER_ID, label_ids=[]
    )


def test_edit_note_save_flashes_result_message(flash_client, monkeypatch):
    monkeypatch.setattr(
        honey_app.todo,
        "update_note",
        MagicMock(return_value="A note can't be empty, add something sweet!"),
    )

    flash_client.post("/edit-note/2", data={"content": "   "})

    with flash_client.session_transaction() as session:
        messages = [message for _, message in session.get("_flashes", [])]
    assert messages == ["A note can't be empty, add something sweet!"]


def test_edit_note_save_missing_field_passes_none(flash_client):
    flash_client.post("/edit-note/2", data={})

    honey_app.todo.update_note.assert_called_once_with(
        2, None, TEST_USER_ID, label_ids=[]
    )


# ---- stylesheet ----

def test_stylesheet_is_served_with_honey_palette(client):
    response = client.get("/static/css/style.css")

    assert response.status_code == 200
    assert response.mimetype == "text/css"
    css = response.get_data(as_text=True)
    for colour in ("#f9af08", "#fff9ec", "#fffefa", "#4a3826", "#e11c8a"):
        assert colour in css
    for selector in (".site-nav a.active", ".note-card", ".button-cancel"):
        assert selector in css
    assert "@media (max-width: 600px)" in css


# ==========================
# LIVE DATABASE INTEGRATION
# ==========================
def run_query(sql, params=()):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()
    finally:
        connection.close()


@pytest.fixture
def live_client(monkeypatch):
    """Flask test client using the real database functions."""
    honey_app.app.config["TESTING"] = True
    monkeypatch.setitem(honey_app.app.config, "SECRET_KEY", "test-secret")
    with honey_app.app.test_client() as test_client:
        with test_client.session_transaction() as flask_session:
            flask_session["user_id"] = TEST_USER_ID
        yield test_client


@pytest.fixture
def clean_notes():
    """Remove only notes created by these tests before and after each test."""
    run_query("DELETE FROM notes WHERE content LIKE %s", (PREFIX + "%",))
    try:
        yield
    finally:
        run_query("DELETE FROM notes WHERE content LIKE %s", (PREFIX + "%",))


def note_id_for(content):
    return run_query("SELECT id FROM notes WHERE content = %s", (content,))[0]["id"]


@needs_db
def test_create_note_live_note_appears_on_both_pages(live_client, clean_notes):
    text = PREFIX + "saved from the form"

    response = live_client.post("/notes", data={"content": text}, follow_redirects=True)

    assert response.status_code == 200
    assert f'<p class="note-content">{text}</p>' in response.get_data(as_text=True)
    assert f'<p class="note-content">{text}</p>' in page(live_client, "/")
    rows = run_query("SELECT content FROM notes WHERE content = %s", (text,))
    assert [row["content"] for row in rows] == [text]


@needs_db
def test_create_note_live_empty_note_is_not_listed(live_client, clean_notes):
    before = run_query("SELECT COUNT(*) AS n FROM notes")[0]["n"]

    response = live_client.post("/notes", data={"content": "   "}, follow_redirects=True)

    assert response.status_code == 200
    assert run_query("SELECT COUNT(*) AS n FROM notes")[0]["n"] == before


@needs_db
def test_delete_note_live_removes_note_from_home(live_client, clean_notes):
    text = PREFIX + "to be deleted"
    live_client.post("/notes", data={"content": text})
    note_id = note_id_for(text)

    response = live_client.post(f"/delete-note/{note_id}", follow_redirects=True)

    assert response.status_code == 200
    assert text not in response.get_data(as_text=True)
    assert run_query("SELECT id FROM notes WHERE id = %s", (note_id,)) == ()


@needs_db
def test_edit_note_live_saves_new_text_and_keeps_date(live_client, clean_notes):
    text = PREFIX + "before edit"
    new_text = PREFIX + "after edit"
    live_client.post("/notes", data={"content": text})
    note_id = note_id_for(text)
    created_before = run_query(
        "SELECT created_at FROM notes WHERE id = %s", (note_id,)
    )[0]["created_at"]

    assert f">{text}</textarea>" in page(live_client, f"/edit-note/{note_id}")
    response = live_client.post(
        f"/edit-note/{note_id}", data={"content": new_text}, follow_redirects=True
    )

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert f'<p class="note-content">{new_text}</p>' in html
    assert f'<p class="note-content">{text}</p>' not in html
    row = run_query("SELECT content, created_at FROM notes WHERE id = %s", (note_id,))[0]
    assert row == {"content": new_text, "created_at": created_before}
