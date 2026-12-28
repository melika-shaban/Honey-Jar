"""Tester tests for get_daily_note (issue 22: note of the day).

Tests are written from the note-of-the-day behaviour:
  * The daily note is one of the notes saved before that day.
  * Notes saved on the day itself are not picked.
  * The same day always shows the same note.
  * Different days do not all show the same note.
  * With no earlier notes, no note is returned.

Test names follow the pattern test_<function>_<what is being varied>.
"""
import os
from datetime import date, datetime, timedelta, timezone
from unittest.mock import MagicMock

import pytest

import src.todo as todo
from src.todo import get_daily_note, get_db_connection

needs_db = pytest.mark.skipif(
    os.environ.get("SE101_NO_DB"),
    reason="no database available in this environment",
)

# Every note written by the live-database tests starts with this, so cleanup
# only touches rows these tests created.
PREFIX = "test-daily-note-"

DAY = date(2026, 11, 18)
TEST_USER_ID = 1


# ==================
# MOCKED UNIT TESTS
# ==================
def make_connection(rows=None):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = rows if rows is not None else []
    return connection, cursor


def make_rows(count):
    return [
        {
            "id": note_id,
            "content": f"note {note_id}",
            "created_at": datetime(2026, 10, note_id, 10, 0, 0),
        }
        for note_id in range(1, count + 1)
    ]


def test_get_daily_note_queries_notes_before_start_of_day(monkeypatch):
    connection, cursor = make_connection(make_rows(3))
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    get_daily_note(TEST_USER_ID, DAY)

    cursor.execute.assert_called_once()
    query, values = cursor.execute.call_args.args
    assert "SELECT id, content, created_at" in query
    assert "FROM notes" in query
    assert "WHERE created_at < %s" in query
    assert "ORDER BY id" in query
    assert values == (datetime(2026, 11, 18, 5, 0, 0), TEST_USER_ID)
    connection.close.assert_called_once_with()


@pytest.mark.parametrize(
    ("day", "expected_utc_midnight"),
    [
        (date(2026, 1, 15), datetime(2026, 1, 15, 5, 0, 0)),
        (date(2026, 7, 15), datetime(2026, 7, 15, 4, 0, 0)),
    ],
)
def test_waterloo_midnight_utc_accounts_for_daylight_saving(day, expected_utc_midnight):
    assert todo.waterloo_midnight_utc(day) == expected_utc_midnight


@pytest.mark.parametrize(
    ("day", "expected_start_of_day_utc"),
    [
        (date(2026, 1, 15), datetime(2026, 1, 15, 5, 0, 0)),
        (date(2026, 7, 15), datetime(2026, 7, 15, 4, 0, 0)),
    ],
)
def test_get_daily_note_queries_from_waterloo_midnight(
    monkeypatch, day, expected_start_of_day_utc
):
    connection, cursor = make_connection()
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert get_daily_note(TEST_USER_ID, day) is None

    query, parameters = cursor.execute.call_args.args
    assert "WHERE created_at < %s AND user_id = %s" in query
    assert parameters == (expected_start_of_day_utc, TEST_USER_ID)
    connection.close.assert_called_once_with()


@pytest.mark.parametrize(
    ("instant", "expected_day"),
    [
        (datetime(2026, 1, 15, 4, 59, 59, tzinfo=timezone.utc), date(2026, 1, 14)),
        (datetime(2026, 1, 15, 5, 0, tzinfo=timezone.utc), date(2026, 1, 15)),
        (datetime(2026, 7, 15, 3, 59, 59, tzinfo=timezone.utc), date(2026, 7, 14)),
        (datetime(2026, 7, 15, 4, 0, tzinfo=timezone.utc), date(2026, 7, 15)),
    ],
)
def test_waterloo_today_uses_local_date_at_midnight(monkeypatch, instant, expected_day):
    class FixedDateTime:
        @classmethod
        def now(cls, tz):
            return instant.astimezone(tz)

    monkeypatch.setattr(todo, "datetime", FixedDateTime)

    assert todo.waterloo_today() == expected_day


def test_get_daily_note_returns_one_of_the_candidates(monkeypatch):
    rows = make_rows(5)
    connection, _ = make_connection(rows)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert get_daily_note(TEST_USER_ID, DAY) in rows


def test_get_daily_note_returns_only_note(monkeypatch):
    rows = make_rows(1)
    connection, _ = make_connection(rows)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert get_daily_note(TEST_USER_ID, DAY) == rows[0]


def test_get_daily_note_same_day_same_note(monkeypatch):
    rows = make_rows(5)
    connection, _ = make_connection(rows)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    first = get_daily_note(TEST_USER_ID, DAY)
    second = get_daily_note(TEST_USER_ID, DAY)

    assert first == second


def test_get_daily_note_different_days_vary(monkeypatch):
    rows = make_rows(5)
    connection, _ = make_connection(rows)
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    picked = {
        get_daily_note(TEST_USER_ID, DAY + timedelta(days=n))["id"]
        for n in range(30)
    }

    assert len(picked) > 1


def test_get_daily_note_returns_none_for_empty_result(monkeypatch):
    connection, cursor = make_connection()
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert get_daily_note(TEST_USER_ID, DAY) is None

    cursor.fetchall.assert_called_once_with()
    connection.close.assert_called_once_with()


def test_get_daily_note_defaults_to_today(monkeypatch):
    connection, cursor = make_connection(make_rows(3))
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)
    monkeypatch.setattr(todo, "waterloo_today", lambda: DAY)

    assert get_daily_note(TEST_USER_ID) == get_daily_note(TEST_USER_ID, DAY)

    _, values = cursor.execute.call_args.args
    assert values == (datetime(2026, 11, 18, 5, 0, 0), TEST_USER_ID)


def test_get_daily_note_reraises_database_error(monkeypatch):
    connection, cursor = make_connection()
    cursor.execute.side_effect = RuntimeError("database unavailable")
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    with pytest.raises(RuntimeError, match="database unavailable"):
        get_daily_note(TEST_USER_ID, DAY)

    connection.close.assert_called_once_with()


# ==========================
# LIVE DATABASE INTEGRATION
# ==========================
# Live tests use days in 1999-2000 so that only the notes inserted here are
# old enough to be candidates.
LIVE_DAY = date(2000, 1, 10)


def run_query(sql, params=()):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()
    finally:
        connection.close()


def insert_notes(rows):
    connection = get_db_connection()
    try:
        with connection.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO notes (content, created_at, user_id) VALUES (%s, %s, %s)",
                [(content, created_at, TEST_USER_ID) for content, created_at in rows],
            )
    finally:
        connection.close()


@pytest.fixture
def clean_notes():
    """Remove only notes created by these tests before and after each test."""
    run_query("DELETE FROM notes WHERE content LIKE %s", (PREFIX + "%",))
    try:
        yield
    finally:
        run_query("DELETE FROM notes WHERE content LIKE %s", (PREFIX + "%",))


@needs_db
def test_get_daily_note_picks_live_note_from_before_day(clean_notes):
    earlier = [
        (PREFIX + "first", datetime(2000, 1, 1, 9, 0, 0)),
        (PREFIX + "second", datetime(2000, 1, 5, 9, 0, 0)),
        (PREFIX + "last minute", datetime(2000, 1, 9, 23, 59, 59)),
    ]
    insert_notes(earlier)

    note = get_daily_note(TEST_USER_ID, LIVE_DAY)

    assert note is not None
    assert (note["content"], note["created_at"]) in earlier


@needs_db
def test_get_daily_note_skips_live_notes_saved_that_day(clean_notes):
    insert_notes(
        [
            (PREFIX + "yesterday", datetime(2000, 1, 9, 17, 0, 0)),
            (PREFIX + "midnight today", datetime(2000, 1, 10, 5, 0, 0)),
            (PREFIX + "later today", datetime(2000, 1, 10, 23, 0, 0)),
        ]
    )

    note = get_daily_note(TEST_USER_ID, LIVE_DAY)

    assert note is not None
    assert note["content"] == PREFIX + "yesterday"


@needs_db
def test_get_daily_note_same_live_note_all_day(clean_notes):
    insert_notes(
        [(PREFIX + f"memory {n}", datetime(2000, 1, n, 9, 0, 0)) for n in range(1, 6)]
    )

    assert get_daily_note(TEST_USER_ID, LIVE_DAY) == get_daily_note(TEST_USER_ID, LIVE_DAY)


@needs_db
def test_get_daily_note_returns_none_without_earlier_notes(clean_notes):
    insert_notes([(PREFIX + "too new", datetime(2000, 1, 10, 9, 0, 0))])

    assert get_daily_note(TEST_USER_ID, date(1999, 1, 1)) is None
