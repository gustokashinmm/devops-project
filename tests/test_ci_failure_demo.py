"""Deliberately failing demonstration. This branch is never merged."""

from fastapi.testclient import TestClient


def test_demonstration_of_failed_pytest_in_ci(client: TestClient) -> None:
    assert client.get("/health").json()["status"] == "deliberately-failing-demo"
