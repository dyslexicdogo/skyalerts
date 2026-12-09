"""The latest-result snapshot: a versioned JSON record of the public payload.

Pure apart from the store calls. Anything that cannot be trusted decodes to None, so a
damaged or newer-format row can never crash a reader.
"""

import json
from dataclasses import dataclass
from datetime import datetime

from skyalerts.store.db import SettingsStore

SCHEMA_VERSION = 1
SNAPSHOT_NAME = "latest"


@dataclass(frozen=True)
class Snapshot:
    payload: dict
    generated_at: datetime


def encode_snapshot(payload: dict, generated_at: datetime) -> str:
    if generated_at.tzinfo is None:
        raise ValueError("generated_at must be timezone-aware")
    return json.dumps(
        {
            "schema_version": SCHEMA_VERSION,
            "generated_at": generated_at.isoformat(),
            "payload": payload,
        }
    )


def decode_snapshot(text: str) -> Snapshot | None:
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    version = data.get("schema_version")
    if isinstance(version, bool) or version != SCHEMA_VERSION:
        return None
    payload = data.get("payload")
    stamp = data.get("generated_at")
    if not isinstance(payload, dict) or not isinstance(stamp, str):
        return None
    try:
        generated_at = datetime.fromisoformat(stamp)
    except ValueError:
        return None
    if generated_at.tzinfo is None:
        return None
    return Snapshot(payload, generated_at)


def save_latest(store: SettingsStore, payload: dict, generated_at: datetime) -> None:
    store.save_snapshot(SNAPSHOT_NAME, encode_snapshot(payload, generated_at), generated_at)


def load_latest(store: SettingsStore) -> Snapshot | None:
    row = store.load_snapshot(SNAPSHOT_NAME)
    return None if row is None else decode_snapshot(row[0])
