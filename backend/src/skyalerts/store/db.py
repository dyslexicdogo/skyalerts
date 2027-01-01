"""SQLite persistence: the owner's saved settings and the latest result snapshots."""

import json
import sqlite3
import threading
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path


class SettingsStore:
    """Key-value settings (values are JSON) plus named snapshots of the latest results.

    The store knows nothing about what the keys or snapshot payloads mean. It can be used from
    several threads: web servers handle each request in a worker thread, and SQLite refuses a
    connection used outside the thread that made it unless told otherwise. One connection is
    shared, with a lock so only one thread uses it at a time. (One connection also keeps a
    ":memory:" database working: every new connection would be a separate, empty one.)
    """

    def __init__(self, database: str | Path = ":memory:") -> None:
        self._connection = sqlite3.connect(str(database), check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock, self._connection:
            self._connection.execute(
                "CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            self._connection.execute(
                "CREATE TABLE IF NOT EXISTS snapshots "
                "(name TEXT PRIMARY KEY, saved_at TEXT NOT NULL, payload TEXT NOT NULL)"
            )

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def set(self, key: str, value: object) -> None:
        """Save a value (anything JSON can hold, including null), replacing any earlier one."""
        self.set_many({key: value})

    def set_many(self, values: Mapping[str, object]) -> None:
        """Save several values in one transaction: all of them, or none if any write fails."""
        rows = [(key, json.dumps(value)) for key, value in values.items()]
        with self._lock, self._connection:  # commits when the block ends, rolls back on error
            self._connection.executemany(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                rows,
            )

    def get(self, key: str, default: object = None) -> object:
        with self._lock:
            row = self._connection.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
        return default if row is None else json.loads(row[0])

    def delete(self, key: str) -> None:
        """Remove a setting, which reverts it to the default. Missing keys are fine."""
        with self._lock, self._connection:
            self._connection.execute("DELETE FROM settings WHERE key = ?", (key,))

    def all(self) -> dict[str, object]:
        with self._lock:
            rows = self._connection.execute("SELECT key, value FROM settings").fetchall()
        return {key: json.loads(value) for key, value in rows}

    def save_snapshot(self, name: str, payload: str, saved_at: datetime) -> None:
        with self._lock, self._connection:
            self._connection.execute(
                "INSERT INTO snapshots (name, saved_at, payload) VALUES (?, ?, ?) "
                "ON CONFLICT(name) DO UPDATE SET "
                "saved_at = excluded.saved_at, payload = excluded.payload",
                (name, saved_at.isoformat(), payload),
            )

    def load_snapshot(self, name: str) -> tuple[str, datetime] | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT payload, saved_at FROM snapshots WHERE name = ?", (name,)
            ).fetchone()
        return None if row is None else (row[0], datetime.fromisoformat(row[1]))
