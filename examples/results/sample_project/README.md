# Generated URL shortener

Run `python app.py --port 8080 --db links.db`.
Run `python -m unittest discover -v`. See API.md for requests and responses.

SQLite stores link mappings and click counts. Opening a short link returns HTTP 302.
Each successful resolution increments its count, including bots and retries.

This is a single-host prototype. Production work includes authentication for creation and statistics, a TLS gateway, abuse controls, rate limits, backups, monitoring and HA. SQLite is not a horizontally scalable database. A future design could use PostgreSQL or a partitioned store, caching and durable asynchronous click processing. That design must address event loss, duplicates and analytics delay. No throughput or availability claim has been measured.
