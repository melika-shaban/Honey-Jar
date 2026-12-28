from unittest.mock import patch

import pymysql
import pytest

from app import app
import todo

HEADLINE = "We can't reach your jar right now."
SUBTEXT = "Please try again in a moment."

# Looks like a real Aiven error, so we can check it never reaches the page
FAKE_ERROR = pymysql.err.OperationalError(
    2003, "Can't connect to MySQL server on 'secret-host-123.aivencloud.com'"
)


@pytest.fixture
def client():
    app.config.update(TESTING=True, SECRET_KEY="test-secret")
    with app.test_client() as test_client:
        with test_client.session_transaction() as session:
            session["user_id"] = 1  # pretend we're logged in
        yield test_client


@pytest.mark.parametrize("path", ["/", "/notes"])
def test_friendly_message_when_database_is_down(client, path):
    with patch("todo.get_db_connection", side_effect=FAKE_ERROR):
        response = client.get(path)

    body = response.get_data(as_text=True)
    assert response.status_code == 503
    assert HEADLINE in body
    assert SUBTEXT in body


def test_no_trace_or_credentials_on_page(client):
    with patch("todo.get_db_connection", side_effect=FAKE_ERROR):
        response = client.get("/notes")

    body = response.get_data(as_text=True)
    assert "Traceback" not in body
    assert "secret-host-123" not in body
    assert "aivencloud" not in body


def test_interface_error_shows_friendly_page_without_leaking_details(client):
    error = pymysql.err.InterfaceError(
        0, "Can't connect to secret-host-123.aivencloud.com"
    )
    with patch("todo.get_db_connection", side_effect=error):
        response = client.get("/notes")

    body = response.get_data(as_text=True)
    assert response.status_code == 503
    assert HEADLINE in body
    assert SUBTEXT in body
    assert "secret-host-123" not in body
    assert "Traceback" not in body


def test_database_recovers_on_a_later_request_without_restart(client):
    with patch("todo.get_labels", side_effect=[FAKE_ERROR, []]) as get_labels:
        unavailable = client.get("/labels")
        recovered = client.get("/labels")

    assert unavailable.status_code == 503
    assert HEADLINE in unavailable.get_data(as_text=True)
    assert recovered.status_code == 200
    assert get_labels.call_count == 2


def test_database_connection_uses_short_connect_timeout():
    with patch("todo.pymysql.connect") as connect:
        todo.get_db_connection()

    assert connect.call_args.kwargs["connect_timeout"] == 5
