"""Tester tests for the writing streak (issue 29).

get_writing_streak is checked against a fake database, so no real connection is
needed. The fake database also says what "today" is, because the streak reads
today from the database clock (CURDATE) so it matches DATE(created_at).

Run from anywhere:  pytest Project/tests/test_streak.py -v
"""
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import MagicMock

import pytest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import app as app_module  # noqa: E402
import todo  # noqa: E402

# What the fake database says today is. It is deliberately not the real date,
# so a streak that used the computer's own clock would fail these tests.
DB_TODAY = date(2026, 3, 14)


def days_ago(n, today=DB_TODAY):
    return today - timedelta(days=n)


def last_params(cursor):
    """Parameters of the most recent query that had any."""
    for call in reversed(cursor.execute.call_args_list):
        if len(call[0]) > 1:
            return call[0][1]
    return None


def fake_connection(dates_by_user, db_today=DB_TODAY):
    """A fake connection. The database clock says db_today, and the streak query
    is answered with the note dates of whichever user id it was given."""
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    # Any column name works for the clock query, so tests don't depend on the alias.
    cursor.fetchone.return_value = defaultdict(lambda: db_today, today=db_today)

    def fetchall():
        params = last_params(cursor)
        user_id = params[0] if params else None
        return [{"note_date": d} for d in dates_by_user.get(user_id, [])]

    cursor.fetchall.side_effect = fetchall
    return connection, cursor


def streak_for(monkeypatch, dates, user_id=1, db_today=DB_TODAY):
    connection, _ = fake_connection({user_id: dates}, db_today)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)
    return todo.get_writing_streak(user_id)


# ---- get_writing_streak: the acceptance criteria ----

def test_notes_on_three_days_in_a_row_gives_3(monkeypatch):
    assert streak_for(monkeypatch, [days_ago(0), days_ago(1), days_ago(2)]) == 3


def test_missing_a_day_resets_the_streak_to_0(monkeypatch):
    # The last note was two days ago, so neither today nor yesterday has one.
    assert streak_for(monkeypatch, [days_ago(2), days_ago(3), days_ago(4)]) == 0


def test_several_notes_on_one_day_count_as_one(monkeypatch):
    dates = [days_ago(0), days_ago(0), days_ago(0), days_ago(1)]
    assert streak_for(monkeypatch, dates) == 2


def test_editing_a_note_keeps_created_at_so_the_streak_is_unchanged(monkeypatch):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = {"id": 3}
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    todo.update_note(3, "edited text", 1)

    update_sql = cursor.execute.call_args[0][0]
    assert update_sql.startswith("UPDATE notes")
    assert "created_at = created_at" in update_sql


def test_each_user_only_sees_their_own_streak(monkeypatch):
    connection, cursor = fake_connection({
        1: [days_ago(0), days_ago(1), days_ago(2)],
        2: [],
    })
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert todo.get_writing_streak(1) == 3
    assert todo.get_writing_streak(2) == 0
    assert last_params(cursor) == (2,)


# ---- get_writing_streak: today comes from the database clock ----

def test_note_saved_this_evening_gives_a_streak_of_1(monkeypatch):
    # The database clock runs ahead of local time, so in the evening it is
    # already the next day there. A note saved just now carries that date too,
    # and the streak must be 1, not 0.
    db_today = date(2026, 3, 15)
    assert streak_for(monkeypatch, [db_today], db_today=db_today) == 1


def test_the_database_is_asked_what_day_it_is(monkeypatch):
    connection, cursor = fake_connection({1: []})
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    todo.get_writing_streak(1)

    asked = " ".join(call[0][0].upper() for call in cursor.execute.call_args_list)
    assert "CURDATE" in asked or "CURRENT_DATE" in asked


# ---- get_writing_streak: edge cases ----

def test_streak_ending_yesterday_still_counts(monkeypatch):
    assert streak_for(monkeypatch, [days_ago(1), days_ago(2), days_ago(3)]) == 3


def test_only_the_run_touching_today_counts(monkeypatch):
    dates = [days_ago(0), days_ago(1), days_ago(3), days_ago(4), days_ago(5)]
    assert streak_for(monkeypatch, dates) == 2


def test_no_notes_gives_0(monkeypatch):
    assert streak_for(monkeypatch, []) == 0


def test_a_single_note_today_gives_1(monkeypatch):
    assert streak_for(monkeypatch, [days_ago(0)]) == 1


def test_query_looks_at_the_day_each_note_was_created(monkeypatch):
    connection, cursor = fake_connection({1: []})
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    todo.get_writing_streak(1)

    asked = " ".join(call[0][0] for call in cursor.execute.call_args_list)
    assert "DATE(created_at)" in asked
    assert "user_id" in asked


def test_connection_is_closed(monkeypatch):
    connection, _ = fake_connection({1: [days_ago(0)]})
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    todo.get_writing_streak(1)

    connection.close.assert_called_once_with()


# ---- the home page ----

@pytest.fixture
def client(monkeypatch):
    """A test client logged in as user 7, with the database calls faked out."""
    for name, value in [("DB_HOST", "x"), ("DB_PORT", "3306"), ("DB_NAME", "x"),
                        ("DB_USER", "x"), ("DB_PASSWORD", "x")]:
        monkeypatch.setenv(name, value)
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = []
    # The jar drawing needs the user's total note count.
    cursor.fetchone.return_value = {"total": 0}
    monkeypatch.setattr(app_module.pymysql, "connect", lambda **kwargs: connection)
    monkeypatch.setattr(app_module, "get_daily_note", lambda user_id: None)
    monkeypatch.setattr(todo, "get_latest_note", lambda user_id: None)
    app_module.app.config.update(TESTING=True, SECRET_KEY="test-secret")
    test_client = app_module.app.test_client()
    with test_client.session_transaction() as sess:
        sess["user_id"] = 7
    return test_client


@pytest.mark.parametrize("streak", [1, 3, 12])
def test_home_page_shows_the_streak(client, monkeypatch, streak):
    monkeypatch.setattr(todo, "get_writing_streak", lambda user_id: streak)

    response = client.get("/")

    assert f"{streak}-day streak!".encode() in response.data


def test_home_page_invites_a_new_streak_at_0(client, monkeypatch):
    monkeypatch.setattr(todo, "get_writing_streak", lambda user_id: 0)

    response = client.get("/")

    assert b"Start a new streak today!" in response.data
    assert b"-day streak!" not in response.data


def test_streak_is_looked_up_for_the_logged_in_user(client, monkeypatch):
    asked_for = []

    def fake_streak(user_id):
        asked_for.append(user_id)
        return 2

    monkeypatch.setattr(todo, "get_writing_streak", fake_streak)

    client.get("/")

    assert set(asked_for) == {7}


def test_open_the_jar_page_still_shows_the_streak(client, monkeypatch):
    monkeypatch.setattr(todo, "get_writing_streak", lambda user_id: 4)

    response = client.get("/open-jar")

    assert b"4-day streak!" in response.data
