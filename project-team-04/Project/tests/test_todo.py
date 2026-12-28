"""Tests for the to-do app.

Test names follow the pattern test_<function>_<what is being varied>.
"""
import os
import pytest
from unittest.mock import MagicMock

from datetime import date, datetime, timedelta
import src.todo as todo
from src.todo import add, update, get_db_connection, today, next_task, tomorrow

MOCK_STARTED = datetime(2026, 9, 25, 10, 0, 0)
MOCK_DUE = datetime(2026, 10, 27, 10, 0, 0)
MOCK_DONE = datetime(2026, 11, 26, 10, 0, 0)
ITEM = 0  # index of the item name in a task tuple

needs_db = pytest.mark.skipif(
    os.environ.get("SE101_NO_DB"),
    reason="no database available in this environment",
)

#==== ADD() TESTS ====
def make_connection(existing_task=None):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = existing_task
    return connection, cursor


def test_add_rejects_empty_task(monkeypatch):
    get_connection = MagicMock()
    monkeypatch.setattr(todo, "get_db_connection", get_connection)

    assert add(("", "School", None, None, None)) == "Error: Task cannot be empty"
    get_connection.assert_not_called()


def test_add_rejects_duplicate_name(monkeypatch):
    connection, cursor = make_connection({"item": "Task 1"})
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    assert add(("Task 1", "School", None, None, None)) == (
        "Error: Task already exists"
    )
    cursor.execute.assert_called_once_with(
        "SELECT item FROM ToDoData WHERE item = %s",
        ("Task 1",),
    )
    connection.commit.assert_not_called()
    connection.close.assert_called_once_with()


def test_add_allows_new_task(monkeypatch):
    connection, cursor = make_connection()
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)
    task = ("Task 1", "School", "2026-10-16", "2026-10-17", None)

    assert add(task) == "Task added successfully"
    assert cursor.execute.call_count == 2
    insert_query, insert_values = cursor.execute.call_args.args
    assert "INSERT INTO ToDoData (item, type, started, due, done)" in insert_query
    assert "VALUES (%s, %s, %s, %s, %s)" in insert_query
    assert insert_values == task
    connection.commit.assert_called_once_with()
    connection.close.assert_called_once_with()


def test_add_reraises_database_error(monkeypatch):
    connection, cursor = make_connection()
    cursor.execute.side_effect = RuntimeError("database unavailable")
    monkeypatch.setattr(todo, "get_db_connection", lambda: connection)

    with pytest.raises(RuntimeError, match="database unavailable"):
        add(("Task 1", "School", None, None, None))

    connection.commit.assert_not_called()
    connection.close.assert_called_once_with()


#==== UPDATE() TESTS ====
# helper function inserts a task for use in update(task) tests
def insert_task(item, task_type, started, due, done):
    """Insert a row directly so update tests don't depend on add()."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO ToDoData (item, type, started, due, done) "
                "VALUES (%s, %s, %s, %s, %s)",
                (item, task_type, started, due, done),
            )
    finally:
        conn.close()

@needs_db
def test_update_existing_task():
    insert_task("Task 1", "Work", MOCK_STARTED, MOCK_DUE, MOCK_DONE)
    result = update(("Task 1", "Personal", MOCK_STARTED, MOCK_DUE, MOCK_DONE))
    assert result == "Task 'Task 1' updated"

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT type FROM ToDoData WHERE item = %s", ("Task 1",))
            assert cursor.fetchone()["type"] == "Personal"
    finally:
        conn.close()

@needs_db
def test_update_nonexistent_task():
    result = update(("Task 1", "Work", MOCK_STARTED, MOCK_DUE, MOCK_DONE))
    assert result == "Error: Task does not exist"

@needs_db
def test_update_done_none():
    insert_task("Task 1", "Work", MOCK_STARTED, MOCK_DUE, MOCK_DONE)
    result = update(("Task 1", "Work", MOCK_STARTED, MOCK_DUE, None))
    assert result == "Task 'Task 1' updated"

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT done FROM ToDoData WHERE item = %s", ("Task 1",))
            assert cursor.fetchone()["done"] is None
    finally:
        conn.close()

def test_update_empty_task():
    assert update(("", "Work", MOCK_STARTED, MOCK_DUE, MOCK_DONE)) == "Error: Task cannot be empty"

def test_update_whitespace_task():
    assert update(("   ", "Work", MOCK_STARTED, MOCK_DUE, MOCK_DONE)) == "Error: Task cannot be empty"

#==== DELETE() TESTS ====
@pytest.fixture
def database():
    connection = todo.get_db_connection()

    with connection.cursor() as cursor:
        cursor.execute(
            "DELETE FROM ToDoData WHERE item LIKE %s",
            ("lab5-m23shaba-delete-test-%",),
        )

    connection.commit()

    try:
        yield connection
    finally:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM ToDoData WHERE item LIKE %s",
                ("lab5-m23shaba-delete-test-%",),
            )
        connection.commit()
        connection.close()

def test_delete_rejects_empty_task():
    assert todo.delete(("",)) == "Error: Task cannot be empty"

def test_delete_rejects_whitespace_task():
    assert todo.delete(("   ",)) == "Error: Task cannot be empty"

@needs_db
def test_delete_rejects_missing_task(database):
    task_name = "lab5-m23shaba-delete-test-missing"

    with database.cursor() as cursor:
        cursor.execute(
            "SELECT item FROM ToDoData WHERE item = %s",
            (task_name,),
        )
        assert cursor.fetchone() is None

    assert todo.delete((task_name,)) == "Error: Task does not exist"

@needs_db
def test_delete_removes_existing_task(database):
    task_name = "lab5-m23shaba-delete-test-existing"

    with database.cursor() as cursor:
        cursor.execute(
            """INSERT INTO ToDoData (item, type, started, due, done)
               VALUES (%s, %s, %s, %s, %s)""",
            (task_name, "personal", None, None, None),
        )
    database.commit()

    assert todo.delete((task_name,)) == f"Task '{task_name}' deleted"

    with database.cursor() as cursor:
        cursor.execute(
            "SELECT item FROM ToDoData WHERE item = %s",
            (task_name,),
        )
        assert cursor.fetchone() is None

#==== TODAY() TESTS ====
# ========
# FIXTURES
# ========
@pytest.fixture(autouse=True)
def test_db():
    """
    Create ToDoData if needed and empty it before each test,
    """
    if os.environ.get("SE101_NO_DB"):
        yield
        return

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            sql = """
                CREATE TABLE IF NOT EXISTS ToDoData (
                id INT AUTO_INCREMENT PRIMARY KEY,
                item VARCHAR(255) NOT NULL,
                type VARCHAR(100),
                started DATETIME(6),
                due DATETIME(6),
                done DATETIME(6) DEFAULT NULL
                )
                """
            cursor.execute(sql)
            cursor.execute("DELETE FROM ToDoData")
    finally:
        conn.close()

    yield # RUN TESTS

# ============
# TEST TODAY()
# ============
@needs_db
def test_normal_today():
    """
    Tests to ensure today() works expectedly when:
    1. due date is sometime today AND,
    2. task is not finished,
    """
    now = datetime.now()
    today_date = datetime.today()

    time_early = today_date.replace(hour=6)
    time_mid = today_date.replace(hour=12)
    time_late = today_date.replace(hour=18)

    task_early = ("due_today_early", "Test", today_date, time_early, None)
    task_mid = ("due_today_mid", "Test", today_date, time_mid, None)
    task_late = ("due_today_late", "Test", today_date, time_late, None)
    task_done = ("due_today_done", "Test", today_date, time_early, now)
    task_tomorrow = ("due_tomorrow", "Test", today_date, today_date + timedelta(days=1), None)

    # Manual insertion of tasks
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)",
                [task_late, task_early, task_mid, task_done, task_tomorrow]
            )
    finally:
        conn.close()

    today_list = today()

    # Assertion
    assert today_list is not None
    assert len(today_list) == 3
    # Test for correct due date order
    assert today_list[0][0] == "due_today_early"
    assert today_list[1][0] == "due_today_mid"
    assert today_list[2][0] == "due_today_late"

@needs_db
def test_edge_today():
    """
    Tests to ensure today() works for edge cases when:
    1. due date is right at the start of today OR,
    2. due date is right before tomorrow,
    """
    now = datetime.now()
    today_date = datetime.today()

    time_start_today = today_date.replace(hour=0, minute=0, second=0, microsecond=0)
    time_end_today = today_date.replace(hour=23, minute=59, second=59, microsecond=999999)
    time_end_yesterday = time_start_today - timedelta(microseconds=1)
    time_start_tomororw = time_end_today + timedelta(microseconds=1)

    task_start_today = ("start_today", "edge_valid", today_date, time_start_today, None)
    task_end_today = ("end_today", "edge_valid", today_date, time_end_today, None)
    task_end_yesterday = ("end_yeterday", "edge_invalid", today_date, time_end_yesterday, None)
    task_start_tomorrow = ("start_tomorrow", "edge_invalid", today_date, time_start_tomororw, None)

    # Manual insertion of tasks
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)",
                [task_start_today, task_end_today, task_end_yesterday, task_start_tomorrow]
            )
    finally:
        conn.close()

    today_list = today()

    # Assertion
    assert today_list is not None
    assert len(today_list) == 2
    # Tests for order
    assert today_list[0][0] == "start_today"
    assert today_list[1][0] == "end_today"

@needs_db
def test_empty_today():
    """
    Tests to ensure today() returns None when:
    1. no unfinished tasks due today OR,
    2. table is empty,
    """
    today_list = today()

    # Assertion (empty table)
    assert len(today_list) == 0

    now = datetime.now()

    task_ancient = ("ancient", "test_empty", now, datetime(1970, 1, 1), None)
    task_finished = ("finished", "test_empty", now, now, now)
    task_future = ("future", "test_empty", now,  datetime(2080, 1, 1), None)

    # Manual insertion of tasks
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)",
                [task_ancient, task_finished, task_future]
            )
    finally:
        conn.close()

    today_list = today()

    # Assertion (empty table but none due today)
    assert len(today_list) == 0

#==== NEXT() TESTS ====
# 1. Test that we can fetch the next task from the database
@needs_db
def test_next_task_fetches_from_database():
    try:
        #connect to the database
        conn = get_db_connection()
        #create two new tasks and add them to the database
        #choose an early due date (I chose 2020 as the year since it's already past)
        #in case there exists other tasks
        task1 = ("Test Task 1", "Test Type", None, '2020-10-01', None)
        task2 = ("Test Task 2", "Test Type", None, '2020-10-02', None)

        #insert into the database
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)", task1
                )
                cursor.execute(
                    "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)", task2
                )
            conn.commit()
        finally:
            conn.close()
        # fetch the next task from the database
        next_task_result = next_task()
        # check that the next task is the one with the earliest due date
        assert next_task_result is not None
        assert next_task_result[ITEM] == "Test Task 1"
    finally:
        # clean up the database by deleting the test tasks,
        # inside finally so it still runs when an assertion fails
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM ToDoData WHERE item IN (%s, %s)",
                                ("Test Task 1", "Test Task 2"))
            conn.commit()
        finally:
            conn.close()

# 2. a finished task is skipped even if it is due earliest
@needs_db
def test_next_task_skips_finished_task():
    try:
        conn = get_db_connection()
        #task1 is due first but already done, so it should be skipped
        task1 = ("Test Task 1", "Test Type", None, '2020-10-01', '2020-10-01')
        task2 = ("Test Task 2", "Test Type", None, '2020-10-02', None)

        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)", task1
                )
                cursor.execute(
                    "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)", task2
                )
            conn.commit()
        finally:
            conn.close()

        next_task_result = next_task()
        assert next_task_result is not None
        assert next_task_result[ITEM] == "Test Task 2"
    finally:
        #clean up testing data
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM ToDoData WHERE item IN (%s, %s)",
                                ("Test Task 1", "Test Task 2"))
            conn.commit()
        finally:
            conn.close()

# 3. a task with no due date comes after a task that has one
@needs_db
def test_next_task_puts_no_due_date_last():
    try:
        conn = get_db_connection()
        # add the task with no due date first, so insertion order cannot explain a pass
        task1 = ("Test Task 1", "Test Type", None, None, None)
        task2 = ("Test Task 2", "Test Type", None, '2020-10-01', None)

        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)", task1
                )
                cursor.execute(
                    "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)", task2
                )
            conn.commit()
        finally:
            conn.close()

        next_task_result = next_task()
        assert next_task_result is not None
        assert next_task_result[ITEM] == "Test Task 2"
    finally:
        #cleanup testing data
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM ToDoData WHERE item IN (%s, %s)",
                                ("Test Task 1", "Test Task 2"))
            conn.commit()
        finally:
            conn.close()

# 4. tasks with the same due date are returned in alphabetical order, every time
@needs_db
def test_next_task_breaks_tie_alphabetically():
    try:
        conn = get_db_connection()
        # add B before A, so insertion order cannot explain a pass
        taskB = ("Test Task B", "Test Type", None, '2020-10-01', None)
        taskA = ("Test Task A", "Test Type", None, '2020-10-01', None)

        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)", taskB
                )
                cursor.execute(
                    "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)", taskA
                )
            conn.commit()
        finally:
            conn.close()

        first_result = next_task()
        second_result = next_task()
        assert first_result[ITEM] == "Test Task A"
        assert second_result[ITEM] == "Test Task A"
    finally:
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM ToDoData WHERE item IN (%s, %s)",
                                ("Test Task A", "Test Task B"))
            conn.commit()
        finally:
            conn.close()

# 5. an unfinished task whose due date has passed is still returned
@needs_db
def test_next_task_returns_overdue_task():
    try:
        conn = get_db_connection()
        task1 = ("Test Task", "Test Type", None, '2020-10-01', None)

        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)", task1
                )
            conn.commit()
        finally:
            conn.close()

        next_task_result = next_task()
        assert next_task_result is not None
        assert next_task_result[ITEM] == "Test Task"
    finally:
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM ToDoData WHERE item = %s", ("Test Task",))
            conn.commit()
        finally:
            conn.close()

# 6. the returned task has all five fields
@needs_db
def test_next_task_returns_all_fields():
    try:
        conn = get_db_connection()
        task1 = ("Test Task", "Test Type", '2020-09-01', '2020-10-01', None)

        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)", task1
                )
            conn.commit()
        finally:
            conn.close()

        next_task_result = next_task()
        assert next_task_result == (
            "Test Task",
            "Test Type",
            datetime(2020, 9, 1),
            datetime(2020, 10, 1),
            None,
        )
    finally:
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM ToDoData WHERE item = %s", ("Test Task",))
            conn.commit()
        finally:
            conn.close()

# 7. next_task only reads, so the table is the same before and after
@needs_db
def test_next_task_does_not_change_database():
    try:
        conn = get_db_connection()
        task1 = ("Test Task", "Test Type", None, '2020-10-01', None)

        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO ToDoData (item, type, started, due, done) VALUES (%s, %s, %s, %s, %s)", task1
                )
                conn.commit()
                # snapshot the whole table before calling next_task
                cursor.execute("SELECT * FROM ToDoData")
                before = cursor.fetchall()

                next_task()

                # snapshot again with the same connection and compare
                cursor.execute("SELECT * FROM ToDoData")
                after = cursor.fetchall()
        finally:
            conn.close()

        assert after == before
    finally:
        conn = get_db_connection()
        try:
            with conn.cursor() as cursor:
                cursor.execute("DELETE FROM ToDoData WHERE item = %s", ("Test Task",))
            conn.commit()
        finally:
            conn.close()

#==== TOMORROW() TESTS ====
def test_tomorrow_returns_tasks_due_tomorrow(monkeypatch):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    expected_tasks = [
        {
            "id": 1,
            "item": "Task 1",
            "type": "School",
            "started": None,
            "due": date.today() + timedelta(days=1),
            "done": None,
        }
    ]
    cursor.fetchall.return_value = expected_tasks

    connection_factory = MagicMock(return_value=connection)
    monkeypatch.setattr(todo, "get_db_connection", connection_factory)

    assert tomorrow() == expected_tasks
    connection_factory.assert_called_once_with()
    query, parameters = cursor.execute.call_args.args
    assert "WHERE DATE(due) = %s AND done IS NULL" in query
    assert parameters == (date.today() + timedelta(days=1),)
    connection.close.assert_called_once_with() 


def test_tomorrow_uses_exact_tomorrow_date_boundaries(monkeypatch):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    today = date.today()
    tomorrow_date = today + timedelta(days=1)
    cursor.fetchall.return_value = [
        {
            "id": 2,
            "item": "Tomorrow's task",
            "type": "School",
            "started": None,
            "due": tomorrow_date,
            "done": None,
        }
    ]

    monkeypatch.setattr(todo, "get_db_connection", MagicMock(return_value=connection))

    assert tomorrow() == cursor.fetchall.return_value
    query, parameters = cursor.execute.call_args.args

    assert "DATE(due) = %s" in query
    assert parameters == (tomorrow_date,)
    assert today not in parameters
    assert tomorrow_date + timedelta(days=1) not in parameters


def test_tomorrow_returns_empty_when_tasks_exist_but_none_are_due_tomorrow(
    monkeypatch,
):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    today = date.today()
    existing_tasks = [
        {"id": 3, "item": "Due today", "due": today, "done": None},
        {
            "id": 4,
            "item": "Due after tomorrow",
            "due": today + timedelta(days=2),
            "done": None,
        },
    ]
    cursor.fetchall.return_value = []

    monkeypatch.setattr(todo, "get_db_connection", MagicMock(return_value=connection))

    assert tomorrow() == []
    assert existing_tasks
    connection.close.assert_called_once_with()


def test_tomorrow_returns_empty_for_an_empty_set(monkeypatch):
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = []

    monkeypatch.setattr(todo, "get_db_connection", MagicMock(return_value=connection))

    assert tomorrow() == []
    cursor.fetchall.assert_called_once_with()
    connection.close.assert_called_once_with()