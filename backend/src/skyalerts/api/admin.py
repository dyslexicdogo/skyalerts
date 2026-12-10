"""The admin API: read, save and revert the owner's settings.

Every route sits behind `authorize`, a function the caller must supply (in production, the
Cloudflare Access check). Forgetting it is impossible: create_admin_router has no default for
it. Validation lives in editable.py and storage in the SettingsStore; this module only turns
them into HTTP. Saving does not yet change what the loop or public API compute (slice 3e).
"""

from collections.abc import Callable, Mapping
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Request
from fastapi.responses import JSONResponse

from skyalerts.editable import SettingError, editable_defaults, validate_override
from skyalerts.store.db import SettingsStore

from skyalerts.api.labels import describe_key

NO_STORE = {"Cache-Control": "no-store"}
BAD_BODY = 'the body must be {"changes": {"<key>": <value>, ...}} with at least one change'


def _reply(content: object, status_code: int = 200) -> JSONResponse:
    """Every admin answer is private: nothing may keep a copy."""
    return JSONResponse(content, status_code=status_code, headers=NO_STORE)

def _describe(key: str) -> dict[str, object]:
    described = describe_key(key)
    return {
        "section": described.section,
        "label": described.label,
        "order": list(described.order),
    }

def _state(overrides: Mapping[str, object]) -> dict[str, object]:
    defaults = editable_defaults()
    effective = {key: overrides.get(key, value) for key, value in defaults.items()}
    # A saved null is a real value (it removes a limit), so look the key up rather than
    # testing the value. Saved keys that match nothing in the defaults are not effective.
    keys = {*defaults, *overrides}
    return {
        "defaults": defaults,
        "overrides": dict(overrides),
        "effective": effective,
        "labels": {key: _describe(key) for key in keys},
    }   



def _check(key: str, value: object, saved: Mapping[str, object]) -> str | None:
    """The reason this value may not be saved, or None if it may."""
    try:
        validate_override(key, value, saved)
    except SettingError as error:
        return str(error)
    except TypeError:
        # Comparing against another value in the same request that is not a number. That
        # value gets its own error; refusing here as well is the safe side.
        return f"{key}: cannot be compared with the other values in this request"
    return None


def _invalid(overrides: Mapping[str, object]) -> dict[str, str]:
    """Key -> reason for every saved setting that is invalid in this combination."""
    defaults = editable_defaults()
    problems: dict[str, str] = {}
    for key, value in overrides.items():
        if key in defaults:  # leftovers from renamed factors are not judged
            reason = _check(key, value, overrides)
            if reason is not None:
                problems[key] = reason
    return problems


def create_admin_router(
    store: SettingsStore,
    invalidate: Callable[[], None],
    authorize: Callable[[Request], None],
) -> APIRouter:
    """Build the admin routes. `invalidate` is called once after any change is saved."""
    router = APIRouter(prefix="/admin/api", dependencies=[Depends(authorize)])

    # Plain `def` on purpose, as in app.py: the store blocks, so FastAPI uses a worker thread.
    @router.get("/settings")
    def read_settings() -> JSONResponse:
        return _reply(_state(store.all()))

    @router.put("/settings")
    def save_settings(body: Annotated[Any, Body()]) -> JSONResponse:
        changes = body.get("changes") if isinstance(body, dict) else None
        if not isinstance(changes, dict) or not changes:
            return _reply({"errors": [{"key": None, "message": BAD_BODY}]}, 422)

        # Judge the batch as it would end up, so the order of keys cannot matter.
        combined = {**store.all(), **changes}
        errors = []
        for key, value in changes.items():
            reason = _check(key, value, combined)
            if reason is not None:
                errors.append({"key": key, "message": reason})
        if errors:
            return _reply({"errors": errors}, 422)

        for key, value in changes.items():
            store.set(key, value)
        invalidate()
        return _reply(_state(store.all()))

    @router.delete("/settings/{key}")
    def revert_setting(key: str) -> JSONResponse:
        saved = store.all()
        if key not in saved and key not in editable_defaults():
            return _reply({"detail": f"unknown setting: {key!r}"}, 404)
        if key not in saved:  # already at its default
            return _reply(_state(saved))

        # Reverting can break a pair (last_hour falling back below a saved first_hour). Refuse
        # if that creates a new problem; problems that were already there are not our concern.
        remaining = {k: v for k, v in saved.items() if k != key}
        before = _invalid(saved)
        errors = [
            {"key": k, "message": message}
            for k, message in _invalid(remaining).items()
            if k not in before
        ]
        if errors:
            return _reply({"errors": errors}, 422)

        store.delete(key)
        invalidate()
        return _reply(_state(remaining))

    return router
