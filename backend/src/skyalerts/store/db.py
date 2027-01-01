"""SQLite persistence: the owner's saved settings, result snapshots and score history."""

import json
import sqlite3
import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class HistoryRow:
    """What one run forecast for one hour. Times are timezone-aware."""

    run_at: datetime
    start: datetime
    lat: float
    lon: float
    readings: dict[str, float]
    scores: dict[str, float | None]


def _utc_text(moment: datetime) -> str:
    """A fixed-width UTC stamp, so that text order in the database is time order."""
    return moment.astimezone(timezone.utc).isoformat(timespec="microseconds")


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
            self._connection.execute(
                "CREATE TABLE IF NOT EXISTS history "
                "(start TEXT NOT NULL, run_at TEXT NOT NULL, lat REAL NOT NULL, "
                "lon REAL NOT NULL, readings TEXT NOT NULL, scores TEXT NOT NULL, "
                "PRIMARY KEY (start, run_at))"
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

    def save_history(self, rows: Iterable[HistoryRow], delete_before: datetime) -> None:
        """Save a run's rows and delete runs made before `delete_before`, in one transaction."""
        values = [
            (
                _utc_text(row.start),
                _utc_text(row.run_at),
                row.lat,
                row.lon,
                json.dumps(row.readings),
                json.dumps(row.scores),
            )
            for row in rows
        ]
        with self._lock, self._connection:
            self._connection.executemany(
                "INSERT OR REPLACE INTO history (start, run_at, lat, lon, readings, scores) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                values,
            )
            self._connection.execute(
                "DELETE FROM history WHERE run_at < ?", (_utc_text(delete_before),)
            )

    def history_for(self, start: datetime) -> list[HistoryRow]:
        """Every run's row for the hour starting at `start`, oldest run first, times in UTC."""
        with self._lock:
            rows = self._connection.execute(
                "SELECT run_at, start, lat, lon, readings, scores FROM history "
                "WHERE start = ? ORDER BY run_at",
                (_utc_text(start),),
            ).fetchall()
        return [
            HistoryRow(
                datetime.fromisoformat(run_at),
                datetime.fromisoformat(hour),
                lat,
                lon,
                json.loads(readings),
                json.loads(scores),
            )
            for run_at, hour, lat, lon, readings, scores in rows
        ]
