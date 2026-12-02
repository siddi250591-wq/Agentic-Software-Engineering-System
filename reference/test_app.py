"""Unit tests and an integration test against a real local HTTP server."""
import http.client
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from app import Store, make_server


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'links.db'
        self.store = Store(self.path)

    def test_create_and_resolve(self):
        code = self.store.create('https://example.com')
        self.assertEqual(self.store.resolve(code), 'https://example.com')

    def test_persistence(self):
        code = self.store.create('https://example.com')
        self.assertEqual(Store(self.path).resolve(code), 'https://example.com')

    def test_invalid_urls(self):
        for value in ('javascript:alert(1)', '/local', 'https://u:p@example.com', None,
                      'https://example.com\r\nX:bad', 'https://x:wrong'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.store.create(value)

    def test_missing_code(self):
        self.assertIsNone(self.store.resolve('missing'))
        self.assertIsNone(self.store.stats('missing'))

    def test_click_count(self):
        code = self.store.create('https://example.com')
        self.store.resolve(code)
        self.store.resolve(code)
        self.assertEqual(self.store.stats(code)['clicks'], 2)

    def test_concurrent_clicks(self):
        code = self.store.create('https://example.com')
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(lambda _: self.store.resolve(code), range(20)))
        self.assertEqual(self.store.stats(code)['clicks'], 20)

    def test_http_lifecycle(self):
        server = make_server('127.0.0.1', 0, self.store)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        def request(method, path, body=None):
            connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
            connection.request(method, path, json.dumps(body) if body is not None else None,
                               {'Content-Type': 'application/json'})
            response = connection.getresponse()
            result = response.status, dict(response.getheaders()), response.read()
            connection.close()
            return result
        try:
            status, _, data = request('POST', '/links', {'url': 'https://example.com'})
            self.assertEqual(status, 201)
            code = json.loads(data)['code']
            status, headers, _ = request('GET', '/' + code)
            self.assertEqual(status, 302)
            self.assertEqual(headers['Location'], 'https://example.com')
            status, _, data = request('GET', '/links/' + code + '/stats')
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(data)['clicks'], 1)
            self.assertEqual(request('GET', '/missing-code')[0], 404)
            self.assertEqual(request('POST', '/links', {'url': 'file:///tmp/a'})[0], 400)
        finally:
            server.shutdown()
            server.server_close()
            worker.join()


if __name__ == '__main__':
    unittest.main()
