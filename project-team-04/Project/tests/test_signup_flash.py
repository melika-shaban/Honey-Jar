"""Implementer tests for the duplicate sign-up fix (issue 42)."""
import os
import sys

import pytest

SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

import app as honey_app


@pytest.fixture
def client():
    honey_app.app.config["TESTING"] = True
    honey_app.app.config["SECRET_KEY"] = "test-secret-key"
    with honey_app.app.test_client() as test_client:
        yield test_client


def test_taken_username_shows_message_not_error(client, monkeypatch):
    monkeypatch.setattr(
        honey_app.todo, "create_user",
        lambda u, p: (None, "That username is taken. Try another!"),
    )

    response = client.post("/signup", data={"username": "demo", "password": "x"})

    assert response.status_code == 200
    assert b"That username is taken. Try another!" in response.data
    assert b"flash-error" in response.data


def test_empty_fields_show_message_not_error(client):
    response = client.post("/signup", data={"username": "", "password": ""})

    assert response.status_code == 200
    assert b"Please enter a username and a password." in response.data
    
def test_post_signup_unexpected_db_exception_raises_error(client, monkeypatch):
    def mock_broken_create_user(username, password):
        raise RuntimeError("Database crash")

    monkeypatch.setattr(honey_app.todo, "create_user", mock_broken_create_user)

    # If TESTING=True in Flask config, Flask often re-raises exceptions 
    # so you can catch them with pytest.raises
    with pytest.raises(RuntimeError, match="Database crash"):
        client.post(
            "/signup",
            data={"username": "testuser", "password": "password123"},
        )