"""Vercel entry point: serves the FastAPI backend as one Python function (see DEPLOY.md)."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.main import app as backend  # noqa: E402


async def app(scope, receive, send):
    # Behind Vercel's proxy every request would otherwise appear to come from the proxy, and all
    # visitors would share one rate limit. Vercel sets x-real-ip itself, overwriting anything the
    # caller sent, so it can be trusted here (and only here).
    if scope["type"] == "http":
        real_ip = dict(scope["headers"]).get(b"x-real-ip")
        if real_ip:
            scope = {**scope, "client": (real_ip.decode("latin-1"), 0)}
    await backend(scope, receive, send)
