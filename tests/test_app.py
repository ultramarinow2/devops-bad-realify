import http.client
import json
import threading
import unittest

import app


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        app.REPOSITORY = app.BookRepository()

    def test_add_and_list(self):
        book = app.REPOSITORY.add("Dune", "Frank Herbert")
        self.assertEqual(book["id"], 1)
        self.assertEqual(len(app.REPOSITORY.list()), 1)

    def test_validation(self):
        with self.assertRaises(app.ValidationError):
            app.REPOSITORY.add("", "author")
        with self.assertRaises(app.ValidationError):
            app.REPOSITORY.add("title", "")

    def test_get_missing(self):
        self.assertIsNone(app.REPOSITORY.get(99))


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.REPOSITORY = app.BookRepository()
        cls.server = app.make_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, method, path, payload=None):
        body = json.dumps(payload).encode() if payload is not None else None
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request(method, path, body=body, headers={"Content-Type": "application/json"})
        response = conn.getresponse()
        data = json.loads(response.read())
        conn.close()
        return response.status, data

    def test_healthz(self):
        status, data = self.request("GET", "/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")

    def test_create_and_read_book(self):
        status, created = self.request(
            "POST", "/api/books", {"title": "Dune", "author": "Frank Herbert"}
        )
        self.assertEqual(status, 201)
        status, fetched = self.request("GET", f"/api/books/{created['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(fetched["title"], "Dune")

    def test_invalid_payload(self):
        status, _ = self.request("POST", "/api/books", {"title": ""})
        self.assertEqual(status, 422)

    def test_unknown_route(self):
        status, _ = self.request("GET", "/missing")
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
