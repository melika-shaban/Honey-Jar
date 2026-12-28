"""Tester tests for searching notes (issue #39).

Tests are written from the acceptance criteria:
  * Searching shows only notes whose text contains the search words,
    ignoring capital letters.
  * Results stay newest first, with their date, time and labels.
  * No matches shows: No memories match "beach" yet.
  * Clearing the search shows all notes again.
  * Search only looks through the logged-in user's notes.

Search only looks at note text. Finding notes by label is a separate feature
(issue 40), so it is not tested here.

Each test opens the real /notes page. The app's own SQL runs against a
temporary in-memory SQLite database, so the tests check which notes the user
sees, not how the query is written. The shared MySQL database is never used.
SQLite is set up to compare text like MySQL's usual case-insensitive collation
and to use MySQL's LIKE rules (including backslash escapes). These tests cannot
confirm which collation the team's real database uses.
"""
import html
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import pytest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import app as honey_app  # noqa: E402
import todo  # noqa: E402

TEST_USER_ID = 39
OTHER_USER_ID = 40

SCHEMA = """
CREATE TABLE notes (
    id INTEGER PRIMARY KEY,
    content TEXT NOT NULL COLLATE NOCASE,
    created_at TEXT NOT NULL,
    edited_at TEXT,
    user_id INTEGER
);
CREATE TABLE labels (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    name TEXT NOT NULL COLLATE NOCASE,
    UNIQUE (user_id, name)
);
CREATE TABLE note_labels (
    note_id INTEGER NOT NULL,
    label_id INTEGER NOT NULL,
    PRIMARY KEY (note_id, label_id)
);
"""


# =======================
# IN-MEMORY TEST DATABASE
# =======================
def mysql_like(pattern, value, escape="\\"):
    """Match like MySQL's LIKE: ignores case, and backslash escapes % and _."""
    if pattern is None or value is None:
        return None
    regex = ""
    characters = iter(str(pattern))
    for character in characters:
        if character == escape:
            regex += re.escape(next(characters, escape))
        elif character == "%":
            regex += ".*"
        elif character == "_":
            regex += "."
        else:
            regex += re.escape(character)
    return re.fullmatch(regex, str(value), re.IGNORECASE | re.DOTALL) is not None


class FakeCursor:
    """Give a SQLite cursor the parts of PyMySQL's DictCursor the app uses."""

    def __init__(self, cursor):
        self.cursor = cursor

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.cursor.close()

    def execute(self, query, params=()):
        query = query.replace("%s", "?").replace("%%", "%")
        self.cursor.execute(query, tuple(params))

    def _to_dict(self, row):
        if row is None:
            return None
        names = [column[0] for column in self.cursor.description]
        result = dict(zip(names, row))
        if "created_at" in result:
            result["created_at"] = datetime.fromisoformat(result["created_at"])
        return result

    def fetchone(self):
        return self._to_dict(self.cursor.fetchone())

    def fetchall(self):
        return [self._to_dict(row) for row in self.cursor.fetchall()]


class FakeConnection:
    """Share one SQLite database between all the app's connections."""

    def __init__(self, database):
        self.database = database

    def cursor(self):
        return FakeCursor(self.database.cursor())

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        # The fixture closes the database after the test.
        pass


class Jar:
    """Add test notes, and open the notes page as the logged-in user."""

    def __init__(self, database, client):
        self.database = database
        self.client = client

    def add_note(self, content, created_at="2026-10-01 09:00:00",
                 labels=(), user_id=TEST_USER_ID):
        note_id = self.database.execute(
            "INSERT INTO notes (content, created_at, user_id) VALUES (?, ?, ?)",
            (content, created_at, user_id),
        ).lastrowid
        for name in labels:
            self.database.execute(
                "INSERT OR IGNORE INTO labels (user_id, name) VALUES (?, ?)",
                (user_id, name),
            )
            self.database.execute(
                "INSERT INTO note_labels (note_id, label_id) "
                "SELECT ?, id FROM labels WHERE user_id = ? AND name = ?",
                (note_id, user_id, name),
            )

    def open(self, search=None, url="/notes"):
        query = None if search is None else {"search": search}
        response = self.client.get(url, query_string=query)
        assert response.status_code == 200
        return response.get_data(as_text=True)

    def search(self, words):
        return shown_notes(self.open(search=words))


@pytest.fixture
def jar(monkeypatch):
    database = sqlite3.connect(":memory:")
    database.create_function("like", 2, mysql_like)
    database.create_function("like", 3, mysql_like)
    database.create_function(
        "CONCAT", -1, lambda *parts: "".join(str(part) for part in parts)
    )
    database.executescript(SCHEMA)
    monkeypatch.setattr(todo, "get_db_connection", lambda: FakeConnection(database))
    # Other test files may have replaced these in the app module's namespace,
    # so point the page at the real search function.
    monkeypatch.setattr(honey_app, "view_notes_newest", todo.view_notes_newest)
    monkeypatch.setitem(honey_app.app.config, "TESTING", True)
    monkeypatch.setitem(honey_app.app.config, "SECRET_KEY", "test-secret")

    with honey_app.app.test_client() as client:
        with client.session_transaction() as session:
            session["user_id"] = TEST_USER_ID
        yield Jar(database, client)
    database.close()


# ============
# PAGE HELPERS
# ============
def note_cards(page):
    """Return the HTML of each note card, in the order shown."""
    return re.findall(
        r'<article class="note-card[^"]*">.*?</article>', page, re.DOTALL
    )


def shown_notes(page):
    """Return the text of each note shown, in order."""
    return [
        html.unescape(
            re.search(r'<p class="note-content">(.*?)</p>', card, re.DOTALL).group(1)
        )
        for card in note_cards(page)
    ]


def card_labels(card):
    return re.findall(r'<li class="label-chip">(.*?)</li>', card)


def link_to(page, text):
    """Return the address of the link whose text contains the given words."""
    for href, content in re.findall(
        r'<a\b[^>]*?href="([^"]*)"[^>]*>(.*?)</a>', page, re.DOTALL
    ):
        if text in content:
            return html.unescape(href)
    pytest.fail(f'no "{text}" link on the page')


# ==========
# SEARCH BAR
# ==========
def test_notes_page_has_a_search_bar(jar):
    page = jar.open()

    assert re.search(r'<form[^>]*method="GET"[^>]*action="/notes"', page)
    assert re.search(r'<input[^>]*name="search"', page)


def test_search_bar_keeps_the_search_words(jar):
    page = jar.open(search="beach day")

    assert re.search(r'<input[^>]*value="beach day"', page)


# ===========================
# MATCHING THE TEXT OF A NOTE
# ===========================
def test_search_shows_only_notes_containing_the_word(jar):
    jar.add_note("Sunset at the beach with friends")
    jar.add_note("Warm soup on a rainy day")

    assert jar.search("beach") == ["Sunset at the beach with friends"]


@pytest.mark.parametrize("words", ["beach", "BEACH", "bEaCh"])
@pytest.mark.parametrize("content", ["a day at the beach", "BEACH day", "Beach walk"])
def test_search_ignores_capital_letters(jar, content, words):
    jar.add_note(content)
    jar.add_note("Warm soup")

    assert jar.search(words) == [content]


def test_search_finds_a_phrase(jar):
    jar.add_note("Had hot chocolate by the fire")
    jar.add_note("Warm soup")

    assert jar.search("Hot Chocolate") == ["Had hot chocolate by the fire"]


def test_search_ignores_spaces_around_the_words(jar):
    jar.add_note("Beach walk")
    jar.add_note("Warm soup")

    assert jar.search("  beach  ") == ["Beach walk"]


@pytest.mark.parametrize(
    ("words", "match", "other"),
    [
        ("mom's", "Dinner at mom's house", "Dinner with a mom"),
        ('"hi"', 'A stranger said "hi"', "A stranger said hi"),
        ("café", "Coffee at the café", "Coffee at home"),
        ("100%", "Got 100% on my quiz", "Walked 100 steps"),
        ("my_cat", "Photos in my_cat folder", "Cuddled my cat"),
    ],
)
def test_search_treats_special_characters_as_plain_text(jar, words, match, other):
    jar.add_note(match)
    jar.add_note(other)

    assert jar.search(words) == [match]


def test_search_is_not_open_to_sql_injection(jar):
    jar.add_note("Beach walk")

    assert jar.search("' OR '1'='1") == []
    assert shown_notes(jar.open()) == ["Beach walk"]


# =============================
# ORDER, DATE, TIME AND LABELS
# =============================
def test_results_are_newest_first(jar):
    jar.add_note("beach middle", "2026-10-03 10:00:00")
    jar.add_note("beach oldest", "2026-10-01 10:00:00")
    jar.add_note("beach newest", "2026-10-03 18:30:00")

    assert jar.search("beach") == ["beach newest", "beach middle", "beach oldest"]


def test_results_show_their_own_date_time_and_labels(jar):
    jar.add_note("beach walk", "2026-10-05 14:30:15", labels=["calm", "friends"])
    jar.add_note("beach picnic", "2026-10-02 08:05:40", labels=["food"])

    cards = note_cards(jar.open(search="beach"))

    assert len(cards) == 2
    assert "beach walk" in cards[0]
    assert "2026-10-05 10:30:15" in cards[0]  # stored in UTC, shown in Waterloo time
    assert card_labels(cards[0]) == ["calm", "friends"]
    assert "beach picnic" in cards[1]
    assert "2026-10-02 04:05:40" in cards[1]
    assert card_labels(cards[1]) == ["food"]


def test_note_with_several_labels_is_shown_once(jar):
    jar.add_note("Family dinner", labels=["calm", "family", "food"])

    assert jar.search("dinner") == ["Family dinner"]


def test_search_finds_an_old_note_that_is_not_in_the_first_ten(jar):
    jar.add_note("beach walk", "2026-01-01 09:00:00")
    for day in range(1, 16):
        jar.add_note(f"soup {day}", f"2026-10-{day:02d} 09:00:00")

    assert jar.search("beach") == ["beach walk"]


def test_show_more_keeps_the_search(jar):
    for day in range(1, 13):
        jar.add_note(f"beach {day}", f"2026-10-{day:02d} 09:00:00")
        jar.add_note(f"soup {day}", f"2026-10-{day:02d} 12:00:00")
    expected = [f"beach {day}" for day in range(12, 0, -1)]

    first_page = jar.open(search="beach")
    assert shown_notes(first_page) == expected[:10]

    second_page = jar.open(url=link_to(first_page, "Show more"))
    assert shown_notes(second_page) == expected
    assert "Show more" not in second_page


# ==========
# NO MATCHES
# ==========
@pytest.mark.parametrize("words", ["beach", "Hot Chocolate"])
def test_no_matches_shows_message_with_the_search_words(jar, words):
    jar.add_note("Warm soup")

    page = jar.open(search=words)

    assert shown_notes(page) == []
    assert f'No memories match "{words}" yet.' in html.unescape(page)


def test_no_matches_message_is_hidden_when_there_are_results(jar):
    jar.add_note("Beach walk")

    assert "No memories match" not in jar.open(search="beach")


def test_no_matches_message_is_hidden_without_a_search(jar):
    assert "No memories match" not in jar.open()


def test_search_words_are_escaped_on_the_page(jar):
    words = "<script>alert(1)</script>"

    page = jar.open(search=words)

    assert words not in page
    assert html.escape(words) in page


# ===================
# CLEARING THE SEARCH
# ===================
@pytest.mark.parametrize("words", ["", "   "])
def test_empty_search_shows_all_notes(jar, words):
    jar.add_note("Beach walk", "2026-10-01 09:00:00")
    jar.add_note("Warm soup", "2026-10-02 09:00:00")

    assert jar.search("beach") == ["Beach walk"]
    assert jar.search(words) == ["Warm soup", "Beach walk"]


@pytest.mark.parametrize("words", ["beach", "no such memory"])
def test_clear_link_shows_all_notes_again(jar, words):
    jar.add_note("Beach walk", "2026-10-01 09:00:00")
    jar.add_note("Warm soup", "2026-10-02 09:00:00")

    results = jar.open(search=words)
    assert "Warm soup" not in shown_notes(results)

    page = jar.open(url=link_to(results, "Clear"))
    assert shown_notes(page) == ["Warm soup", "Beach walk"]
    assert not re.search(rf'<input[^>]*value="{words}"', page)


# =============================
# ONLY THE LOGGED-IN USER'S NOTES
# =============================
def test_search_does_not_show_another_users_notes(jar):
    jar.add_note("My beach walk")
    jar.add_note("Their beach walk", user_id=OTHER_USER_ID)

    assert jar.search("beach") == ["My beach walk"]


def test_search_matching_only_another_users_notes_shows_nothing(jar):
    jar.add_note("Warm soup")
    jar.add_note("Their beach walk", user_id=OTHER_USER_ID)

    assert jar.search("beach") == []


def test_logged_out_visitor_cannot_search(jar):
    jar.add_note("Beach walk")
    with jar.client.session_transaction() as session:
        session.clear()

    response = jar.client.get("/notes?search=beach")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    assert "Beach walk" not in response.get_data(as_text=True)
