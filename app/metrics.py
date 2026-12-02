"""Prometheus instrumentation scoped to one FastAPI application."""

from collections.abc import Iterator
from time import perf_counter

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    Info,
    ProcessCollector,
    generate_latest,
)
from prometheus_client.core import GaugeMetricFamily
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.store import InMemoryStore

HTTP_METHODS = frozenset(
    {"GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "TRACE", "CONNECT"}
)


class OrderCollector:
    def __init__(self, store: InMemoryStore) -> None:
        self.store = store

    def collect(self) -> Iterator[GaugeMetricFamily]:
        orders = GaugeMetricFamily(
            "shop_orders", "Orders currently in memory by status", labels=["status"]
        )
        for status, count in self.store.order_counts().items():
            orders.add_metric([status.value], count)
        yield orders


class ShopMetrics:
    def __init__(self, store: InMemoryStore, version: str) -> None:
        self.registry = CollectorRegistry()
        ProcessCollector(registry=self.registry)
        self.registry.register(OrderCollector(store))
        Info("shop_build", "Shop API version", registry=self.registry).info(
            {"version": version}
        )
        self.requests = Counter(
            "shop_http_requests_total",
            "HTTP responses by method, route and status",
            ("method", "route", "status"),
            registry=self.registry,
        )
        self.duration = Histogram(
            "shop_http_request_duration_seconds",
            "HTTP response time in seconds",
            ("method", "route"),
            buckets=(0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1, 0.3, 0.5, 1, 2, 5),
            registry=self.registry,
        )

    def scrape(self) -> Response:
        return Response(
            generate_latest(self.registry),
            headers={"content-type": CONTENT_TYPE_LATEST},
        )


class HttpMetricsMiddleware:
    def __init__(self, app: ASGIApp, metrics: ShopMetrics) -> None:
        self.app = app
        self.metrics = metrics

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/metrics":
            await self.app(scope, receive, send)
            return

        started = perf_counter()
        status = None

        async def record_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, record_status)
        except Exception:
            if status is None:
                status = 500
            raise
        finally:
            if status is not None:
                method = scope["method"]
                if method not in HTTP_METHODS:
                    method = "OTHER"
                route = getattr(scope.get("route"), "path_format", None) or "unmatched"
                self.metrics.requests.labels(method, route, str(status)).inc()
                self.metrics.duration.labels(method, route).observe(
                    perf_counter() - started
                )
