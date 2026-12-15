
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException

from app.main import app, health_check, hash_password, verify_password


def get_endpoint(path):
    return next(
        route.endpoint
        for route in app.routes
        if getattr(route, "path", None) == path
    )


def test_api_information():
    api_endpoint = get_endpoint("/api")
    response = api_endpoint()

    assert response["application"] == "VibeStream"
    assert response["health"] == "/api/health"


@patch("app.main.get_connection")
def test_health_check_success(mock_connection):
    mock_conn = MagicMock()
    mock_connection.return_value.__enter__.return_value = mock_conn

    response = health_check()

    assert response["status"] == "healthy"
    assert response["database"] == "connected"
    mock_conn.execute.assert_called_once_with("SELECT 1")


@patch("app.main.get_connection")
def test_health_check_database_failure(mock_connection):
    mock_connection.side_effect = Exception("Database unavailable")

    with pytest.raises(HTTPException) as error:
        health_check()

    assert error.value.status_code == 503
    assert error.value.detail == "Database connection failed"


def test_password_hash_and_verify():
    password = "TestPassword123"

    stored_hash = hash_password(password)

    assert stored_hash.startswith("scrypt$")
    assert verify_password(password, stored_hash)
    assert not verify_password("WrongPassword123", stored_hash)


def test_invalid_password_hash():
    assert not verify_password("password", "invalid-hash")
