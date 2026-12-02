from fastapi.testclient import TestClient
from prometheus_client.parser import text_string_to_metric_families

from app.config import Settings
from app.main import create_app


def samples(client: TestClient) -> dict[tuple[str, tuple], float]:
    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    return {
        (sample.name, tuple(sorted(sample.labels.items()))): sample.value
        for family in text_string_to_metric_families(response.text)
        for sample in family.samples
    }


def test_http_metrics_use_route_templates_and_are_isolated(client: TestClient) -> None:
    client.get("/products/1")
    client.get("/products/923456")
    client.get("/nonexistent/784512")
    values = samples(client)

    def key(route: str, status: str) -> tuple:
        return (("method", "GET"), ("route", route), ("status", status))

    assert values["shop_http_requests_total", key("/products/{product_id}", "200")] == 1
    assert values["shop_http_requests_total", key("/products/{product_id}", "404")] == 1
    assert values["shop_http_requests_total", key("unmatched", "404")] == 1
    assert (
        values[
            "shop_http_request_duration_seconds_count",
            (("method", "GET"), ("route", "/products/{product_id}")),
        ]
        == 2
    )
    assert values["shop_build_info", (("version", "test"),)] == 1
    assert not any(("route", "/metrics") in labels for _, labels in samples(client))

    with TestClient(create_app(Settings(app_version="second"))) as second:
        assert not any(
            name == "shop_http_requests_total" for name, _ in samples(second)
        )


def test_order_metrics_follow_successful_state_transitions(client: TestClient) -> None:
    def create() -> int:
        response = client.post(
            "/orders", json={"items": [{"product_id": 1, "quantity": 1}]}
        )
        assert response.status_code == 201
        return response.json()["id"]

    created, paid, cancelled = [create() for _ in range(3)]
    assert client.get(f"/orders/{created}").json()["status"] == "created"
    assert client.post(f"/orders/{paid}/pay").status_code == 200
    assert client.post(f"/orders/{paid}/pay").status_code == 409
    assert client.post(f"/orders/{cancelled}/cancel").status_code == 200
    values = samples(client)
    for status in ("created", "paid", "cancelled"):
        assert values["shop_orders", (("status", status),)] == 1


def test_http_metrics_bound_unknown_method_labels(client: TestClient) -> None:
    assert client.request("CUSTOM", "/products/1").status_code == 405
    labels = (
        ("method", "OTHER"),
        ("route", "/products/{product_id}"),
        ("status", "405"),
    )
    assert samples(client)["shop_http_requests_total", labels] == 1


def test_unhandled_error_is_counted_once() -> None:
    app = create_app(Settings(_env_file=None))

    @app.get("/broken")
    def broken() -> None:
        raise RuntimeError("test failure")

    with TestClient(app, raise_server_exceptions=False) as client:
        assert client.get("/broken").status_code == 500
        labels = (("method", "GET"), ("route", "/broken"), ("status", "500"))
        assert samples(client)["shop_http_requests_total", labels] == 1
