"""Verify a running deployment via HTTP using the Python standard library."""

import argparse
import json
import os
from time import monotonic, sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import ProxyHandler, Request, build_opener

HTTP = build_opener(ProxyHandler({}))
ORDER = {"items": [{"product_id": 1, "quantity": 1}]}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(message)


def request(base: str, path: str, status: int = 200, body: dict | None = None) -> str:
    payload = None if body is None else json.dumps(body).encode()
    headers = {} if body is None else {"Content-Type": "application/json"}
    req = Request(base.rstrip("/") + path, data=payload, headers=headers)
    try:
        response = HTTP.open(req, timeout=5)
    except HTTPError as error:
        response = error
    with response:
        content = response.read().decode()
        require(
            response.code == status,
            f"{req.get_method()} {path}: expected HTTP {status}, got {response.code}",
        )
    return content


def smoke_api(base: str, expected_version: str | None) -> str:
    health = json.loads(request(base, "/health"))
    require(health["status"] == "ok", "Health status must be ok")
    version = health["version"]
    if expected_version is not None:
        require(
            version == expected_version, f"Unexpected application version: {version}"
        )
    items = json.loads(request(base, "/products?limit=1"))["items"]
    require(len(items) == 1 and items[0]["id"] == 1, "Expected seeded product #1")
    product = json.loads(request(base, "/products/1"))
    require(product["id"] == 1, "Expected product #1 in detail response")
    request(base, "/products?limit=0", 422)

    created = json.loads(request(base, "/orders", 201, ORDER))
    order_id = created["id"]
    require(created["status"] == "created", "New order must be created")
    detail = json.loads(request(base, f"/orders/{order_id}"))
    require(detail["id"] == order_id, "Order detail must match created order")
    paid = json.loads(request(base, f"/orders/{order_id}/pay", body={}))
    require(paid["status"] == "paid", "Payment must move the order to paid")
    request(base, f"/orders/{order_id}/cancel", 409, {})

    created = json.loads(request(base, "/orders", 201, ORDER))
    cancelled = json.loads(request(base, f"/orders/{created['id']}/cancel", body={}))
    require(cancelled["status"] == "cancelled", "Cancellation must be applied")
    orders = json.loads(request(base, "/orders?status=cancelled"))
    require(orders["total"] >= 1, "Cancelled order must be listed")
    require("shop_http_requests_total" in request(base, "/metrics"), "Metrics missing")
    print(f"REST smoke passed (version {version})")
    return version


def wait_for_sample(base: str, path: str, expression: str) -> None:
    query = "?" + urlencode({"query": expression})
    deadline = monotonic() + 30
    while True:
        samples = json.loads(request(base, path + query))["data"]["result"]
        if any(float(sample["value"][1]) > 0 for sample in samples):
            return
        require(monotonic() < deadline, f"No positive sample for {expression}")
        sleep(1)


def check_monitoring(prometheus: str, grafana: str) -> None:
    require(bool(request(prometheus, "/-/ready")), "Prometheus readiness body missing")
    require(
        json.loads(request(grafana, "/api/health"))["database"] == "ok", "Grafana DB"
    )
    dashboard = json.loads(request(grafana, "/api/dashboards/uid/shop-api"))[
        "dashboard"
    ]
    require(
        len(dashboard["panels"]) == 6, "Expected six panels in the Grafana dashboard"
    )

    wait_for_sample(prometheus, "/api/v1/query", 'up{job="shop"} == 1')
    wait_for_sample(
        grafana,
        "/api/datasources/proxy/uid/shop-prometheus/api/v1/query",
        'sum(shop_http_requests_total{job="shop",method="POST",route="/orders",status="201"})',
    )
    print("Prometheus target is up and Grafana returns order creation metrics")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--version", default=os.environ.get("EXPECTED_VERSION"))
    parser.add_argument("--monitoring", action="store_true")
    parser.add_argument("--prometheus-url", default="http://127.0.0.1:9090")
    parser.add_argument("--grafana-url", default="http://127.0.0.1:3000")
    args = parser.parse_args()
    try:
        smoke_api(args.base_url, args.version)
        if args.monitoring:
            check_monitoring(args.prometheus_url, args.grafana_url)
    except URLError as error:
        raise SystemExit(f"HTTP connection failed: {error.reason}") from error


if __name__ == "__main__":
    main()
