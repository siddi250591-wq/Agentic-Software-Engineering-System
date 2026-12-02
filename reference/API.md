# API contract

The service accepts JSON and returns JSON, except for redirects.

| Operation | Request | Successful response | Failure response |
|---|---|---|---|
| Create a link | `POST /links` with `{"url":"https://example.com"}` | HTTP 201 with `{"code":"abc123","short_path":"/abc123"}` | HTTP 400 for invalid input; HTTP 503 for storage failure |
| Open a short link | `GET /{code}` | HTTP 302 with the original address in the `Location` header | HTTP 404 for unknown codes; HTTP 503 for storage failure |
| Read statistics | `GET /links/{code}/stats` | HTTP 200 with `{"code":"abc123","clicks":1}` | HTTP 404 for unknown codes; HTTP 503 for storage failure |

The database stores a unique `code`, its original `url`, and a nonnegative
`clicks` count. A successful resolution increases the count by one. These are
resolution requests, not unique people. Redirects use `Cache-Control: no-store`.
Input URLs must be absolute HTTP(S) ASCII URLs without embedded credentials,
spaces or control characters. International URLs must be encoded beforehand.

For testability, `app.py` exposes `Store(path)` with `create(url)`,
`resolve(code)` and `stats(code)` methods, plus `make_server(host, port, store)`.
`create` raises ValueError for invalid URLs; missing codes return None.
The returned server must support ephemeral port 0 and expose `server_port`.
Run the application using `python app.py --port 8080 --db links.db`.
