"""Small URL shortener: HTTP API, SQLite persistence and total click counts."""
import argparse
import json
import re
import secrets
import sqlite3
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

# The brownfield example starts with this flag set to False.
ENABLE_ANALYTICS = False


class Store:
    def __init__(self, path):
        self.path = str(path)
        with self.connection() as db:
            db.execute('CREATE TABLE IF NOT EXISTS links '
                       '(code TEXT PRIMARY KEY, url TEXT NOT NULL, clicks INTEGER NOT NULL DEFAULT 0)')

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            with db:
                yield db
        finally:
            db.close()

    def create(self, url):
        if not isinstance(url, str) or len(url) > 2048:
            raise ValueError('A URL of at most 2048 characters is required')
        if any(ord(c) < 33 or ord(c) > 126 for c in url) or '\\' in url:
            raise ValueError('Use an ASCII URL without spaces or control characters')
        parts = urlsplit(url)
        if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password:
            raise ValueError('An absolute HTTP(S) URL without credentials is required')
        _ = parts.port
        for _ in range(5):
            code = secrets.token_urlsafe(6)
            try:
                with self.connection() as db:
                    db.execute('INSERT INTO links(code, url) VALUES (?, ?)', (code, url))
                return code
            except sqlite3.IntegrityError:
                continue
        raise RuntimeError('Could not allocate a code; retry')

    def resolve(self, code):
        with self.connection() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT url FROM links WHERE code=?', (code,)).fetchone()
            if row:
                db.execute('UPDATE links SET clicks=clicks+1 WHERE code=?', (code,))
                return row[0]
        return None

    def stats(self, code):
        with self.connection() as db:
            row = db.execute('SELECT clicks FROM links WHERE code=?', (code,)).fetchone()
        return {'code': code, 'clicks': row[0]} if row else None


def make_server(host, port, store):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def reply(self, status, body=None, location=None):
            data = json.dumps(body).encode() if body is not None else b''
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            if location:
                self.send_header('Location', location)
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            if self.path != '/links':
                return self.reply(404, {'error': 'Not found'})
            try:
                size = int(self.headers.get('Content-Length', '-1'))
                if size < 0 or size > 4096 or self.headers.get('Transfer-Encoding'):
                    return self.reply(400, {'error': 'Invalid body size or encoding'})
                body = json.loads(self.rfile.read(size))
                if not isinstance(body, dict):
                    raise ValueError('A JSON object is required')
                code = store.create(body.get('url'))
                self.reply(201, {'code': code, 'short_path': '/' + code})
            except (ValueError, UnicodeError):
                self.reply(400, {'error': 'Invalid JSON or URL'})
            except (sqlite3.Error, RuntimeError):
                self.reply(503, {'error': 'Storage unavailable; retry'})

        def do_GET(self):
            try:
                path = urlsplit(self.path).path
                match = re.fullmatch(r'/links/([A-Za-z0-9_-]+)/stats', path)
                if match and ENABLE_ANALYTICS:
                    stats = store.stats(match[1])
                    return self.reply(200, stats) if stats else self.reply(404, {'error': 'Not found'})
                match = re.fullmatch(r'/([A-Za-z0-9_-]+)', path)
                target = store.resolve(match[1]) if match else None
                return self.reply(302, location=target) if target else self.reply(404, {'error': 'Not found'})
            except ValueError:
                self.reply(400, {'error': 'Invalid path'})
            except sqlite3.Error:
                self.reply(503, {'error': 'Storage unavailable; retry'})

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8080)
    parser.add_argument('--db', default='links.db')
    args = parser.parse_args()
    server = make_server('127.0.0.1', args.port, Store(args.db))
    print(f'Listening on http://127.0.0.1:{args.port}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
