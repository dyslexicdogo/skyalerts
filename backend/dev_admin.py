from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request

from skyalerts.api.admin import create_admin_router
from skyalerts.api.admin_page import (
    create_admin_page_router,
    load_admin_html,
    load_admin_script,
    load_admin_style,
)
from skyalerts.store.db import SettingsStore


def allow(request: Request) -> None:
    return None


app = FastAPI()
app.include_router(create_admin_router(SettingsStore(Path("/tmp/sky-dev.db")), lambda: None, allow))
app.include_router(
    create_admin_page_router(allow, load_admin_html(), load_admin_script(), load_admin_style())
)

uvicorn.run(app, host="127.0.0.1", port=8765)
