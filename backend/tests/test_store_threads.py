"""The store must work from other threads, because FastAPI runs its handlers in a thread pool."""

import threading
from datetime import datetime, timezone

import pytest

from skyalerts.store.db import SettingsStore


@pytest.fixture(params=["memory", "file"])
def store(request, tmp_path):
    database = ":memory:" if request.param == "memory" else tmp_path / "skyalerts.db"
    store = SettingsStore(database)
    yield store
    store.close()


def in_thread(function):
    """Run `function` in another thread and return the error it raised, or None."""
    errors = []

    def target():
        try:
            function()
        except BaseException as error:  # the test wants to see any failure
            errors.append(error)

    thread = threading.Thread(target=target)
    thread.start()
    thread.join()
    return errors[0] if errors else None


def test_a_store_made_in_one_thread_can_be_written_from_another(store):
    assert in_thread(lambda: store.set("alert.stargazing.minimum_score", 70)) is None
    assert store.get("alert.stargazing.minimum_score") == 70


def test_reading_and_deleting_from_another_thread(store):
    store.set("a", 1)
    error = in_thread(lambda: (store.get("a"), store.all(), store.delete("a")))
    assert error is None
    assert store.get("a") is None


def test_snapshots_can_be_saved_from_another_thread(store):
    saved_at = datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc)
    assert in_thread(lambda: store.save_snapshot("latest", "{}", saved_at)) is None
    assert store.load_snapshot("latest") == ("{}", saved_at)


def test_many_threads_writing_at_once_lose_nothing(store):
    errors = []

    def writer(number: int) -> None:
        try:
            for i in range(25):
                store.set(f"key.{number}.{i}", i)
        except BaseException as error:
            errors.append(error)

    threads = [threading.Thread(target=writer, args=(n,)) for n in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert len(store.all()) == 8 * 25
