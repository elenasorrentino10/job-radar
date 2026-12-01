"""radar-core: the small HTTP service n8n calls.

POST /run      body {"items": [{"source": ..., "raw": {...}}], "dry_run": false}
               -> scored jobs + digest in Markdown, Slack text and HTML
GET  /         the latest digest as a web page (no email or Slack needed)
GET  /health
"""
from __future__ import annotations

import os
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .dedupe import SeenStore
from .profile import load_profile
from .radar import run


class RunRequest(BaseModel):
    items: list[dict] = []
    dry_run: bool = False  # score without remembering what was sent


def _today() -> datetime:
    fixed = os.environ.get("JOB_RADAR_TODAY")  # demo/CI: a fixed date gives the same digest every time
    if fixed:
        return datetime.fromisoformat(fixed).replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def create_app(profile_path: str | None = None, db_path: str | None = None) -> FastAPI:
    app = FastAPI(title="job-radar core", version="0.1.0")
    profile = load_profile(profile_path)
    store = SeenStore(db_path or os.environ.get("JOB_RADAR_DB", "var/seen.sqlite"))
    state: dict = {"last": None}

    @app.get("/health")
    def health():
        return {"ok": True, "profile": profile.name, "seen": store.count()}

    @app.post("/run")
    def run_radar(req: RunRequest):
        result = run(req.items, profile, store, today=_today(), mark_sent=not req.dry_run)
        state["last"] = result
        return result

    @app.get("/", response_class=HTMLResponse)
    def latest():
        if state["last"] is None:
            return "<p style='font:15px system-ui'>No digest yet. Run the n8n workflow, or <code>make demo</code>.</p>"
        return state["last"]["digest_html"]

    return app
