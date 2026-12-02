"""Tests for the health endpoint and application wiring."""

import runpy
from unittest.mock import Mock

import pytest
import uvicorn
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health_returns_200(client: TestClient) -> None:
    assert client.get("/health").status_code == 200


def test_health_reports_version_and_uptime(client: TestClient) -> None:
    data = client.get("/health").json()
    assert data["status"] == "ok"
    assert data["version"] == "test"
    assert data["uptime_seconds"] >= 0


def test_catalog_is_seeded_on_startup(client: TestClient) -> None:
    data = client.get("/products").json()
    assert data["total"] == 10
    assert data["items"][0]["title"] == "Wireless Mouse"


def test_each_application_has_its_own_store(settings: Settings) -> None:
    first, second = create_app(settings), create_app(settings)
    with TestClient(first) as client_a, TestClient(second) as client_b:
        client_a.post("/orders", json={"items": [{"product_id": 1, "quantity": 1}]})
        assert client_a.get("/orders").json()["total"] == 1
        assert client_b.get("/orders").json()["total"] == 0


def test_module_entry_point_uses_environment_and_one_worker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_HOST", "127.0.0.1")
    monkeypatch.setenv("APP_PORT", "8123")
    monkeypatch.setenv("LOG_LEVEL", "WARNING")
    monkeypatch.setattr("app.config.get_settings", Settings)
    run = Mock()
    monkeypatch.setattr(uvicorn, "run", run)

    runpy.run_module("app", run_name="__main__")

    run.assert_called_once_with(
        "app.main:app",
        host="127.0.0.1",
        port=8123,
        log_level="warning",
        workers=1,
    )
