"""Demo service used as the FlowUp agent rollout target.

A small, dependency-free HTTP API that behaves like a real backend: it has
validation, health checks, an in-memory repository and tests. It is deployed
by the FlowUp agent on the customer server.
"""

from __future__ import annotations

import json
import os
import re
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

APP_NAME = "library-api"
APP_VERSION = os.getenv("APP_VERSION", "1.4.2")

ID_PATTERN = re.compile(r"^/api/books/(\d+)$")


class ValidationError(ValueError):
    pass


class BookRepository:
    """Thread-safe in-memory store. Replace with a database in a real service."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._items: dict[int, dict[str, Any]] = {}
        self._next_id = 1

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(item) for item in self._items.values()]

    def get(self, book_id: int) -> dict[str, Any] | None:
        with self._lock:
            item = self._items.get(book_id)
            return dict(item) if item else None

    def add(self, title: str, author: str) -> dict[str, Any]:
        title = title.strip()
        author = author.strip()
        if not title:
            raise ValidationError("title is required")
        if len(title) > 200:
            raise ValidationError("title is too long")
        if not author:
            raise ValidationError("author is required")
        with self._lock:
            item = {"id": self._next_id, "title": title, "author": author}
            self._items[item["id"]] = item
            self._next_id += 1
            return dict(item)


REPOSITORY = BookRepository()


def route_get(path: str) -> tuple[int, Any]:
    if path == "/healthz":
        return HTTPStatus.OK, {"status": "ok", "version": APP_VERSION}
    if path == "/api/books":
        return HTTPStatus.OK, {"items": REPOSITORY.list()}
    match = ID_PATTERN.match(path)
    if match:
        book = REPOSITORY.get(int(match.group(1)))
        if book is None:
            return HTTPStatus.NOT_FOUND, {"error": "book not found"}
        return HTTPStatus.OK, book
    if path == "/":
        return HTTPStatus.OK, {
            "service": APP_NAME,
            "version": APP_VERSION,
            "endpoints": ["/healthz", "/api/books"],
        }
    return HTTPStatus.NOT_FOUND, {"error": "not found"}


def route_post(path: str, payload: dict[str, Any]) -> tuple[int, Any]:
    if path != "/api/books":
        return HTTPStatus.NOT_FOUND, {"error": "not found"}
    try:
        book = REPOSITORY.add(
            title=str(payload.get("title", "")),
            author=str(payload.get("author", "")),
        )
    except ValidationError as exc:
        return HTTPStatus.UNPROCESSABLE_ENTITY, {"error": str(exc)}
    return HTTPStatus.CREATED, book


class Handler(BaseHTTPRequestHandler):
    server_version = f"{APP_NAME}/{APP_VERSION}"

    def _send(self, status: int, payload: Any) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - stdlib naming
        status, payload = route_get(self.path.split("?")[0])
        self._send(status, payload)

    def do_POST(self) -> None:  # noqa: N802 - stdlib naming
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length else b"{}"
            payload = json.loads(raw or b"{}")
        except (ValueError, json.JSONDecodeError):
            self._send(HTTPStatus.BAD_REQUEST, {"error": "invalid json"})
            return
        if not isinstance(payload, dict):
            self._send(HTTPStatus.BAD_REQUEST, {"error": "object expected"})
            return
        status, result = route_post(self.path.split("?")[0], payload)
        self._send(status, result)

    def log_message(self, format: str, *args: Any) -> None:
        print(f"{self.address_string()} {format % args}", flush=True)


def make_server(host: str = "0.0.0.0", port: int = 8000) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), Handler)


def main() -> None:
    host = os.getenv("APP_HOST", "0.0.0.0")
    port = int(os.getenv("APP_PORT", "8000"))
    server = make_server(host, port)
    print(f"{APP_NAME} {APP_VERSION} listening on {host}:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
