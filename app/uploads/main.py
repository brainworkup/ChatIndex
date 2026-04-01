"""Main entry point — NiceGUI owns the server, FastAPI routes mount onto it.

Run with:
    .venv-ui/bin/python -m app.main

Architecture:
    /app/*   → NiceGUI  (document explorer, tree viewer, upload, export)
    /chat/*  → Chainlit (streaming LLM chat over patient documents)
    /api/*   → FastAPI  (REST endpoints for programmatic access)
"""

from __future__ import annotations

import logging

from nicegui import app, ui

from app import config, telemetry
from app import patients as db
from app.api import router as api_router
from app.theme import HEAD_HTML

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Initialize
# ---------------------------------------------------------------------------

telemetry.setup_telemetry()
db.init_db()

# Inject design-system fonts + CSS custom properties into every page
ui.add_head_html(HEAD_HTML, shared=True)

# Mount FastAPI REST routes onto NiceGUI's built-in FastAPI app
app.include_router(api_router)
telemetry.instrument_fastapi(app)


# ---------------------------------------------------------------------------
# Root redirect
# ---------------------------------------------------------------------------

@ui.page("/")
def root():
    """Redirect root to /app"""
    return ui.navigate.to("/app")


# ---------------------------------------------------------------------------
# Register NiceGUI pages
# ---------------------------------------------------------------------------

try:
    from app.explorer import register_pages

    register_pages()
    logger.info("NiceGUI pages registered")
except Exception as e:
    logger.exception("Failed to register NiceGUI pages: %s", e)


# ---------------------------------------------------------------------------
# Mount Chainlit
# ---------------------------------------------------------------------------

try:
    from chainlit.utils import mount_chainlit

    mount_chainlit(app=app, target="app/chat.py", path="/chat")
    logger.info("Chainlit mounted at /chat")
except ImportError as e:
    logger.warning("Chainlit not available: %s", e)
except Exception as e:
    logger.exception("Could not mount Chainlit: %s", e)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    ui.run(
        host=config.APP_HOST,
        port=config.APP_PORT,
        title="PageIndex Neuropsych RAG",
        favicon="🧠",
        dark=False,
        reload=False,
        storage_secret=config.APP_SECRET,
        show=False,  # Don't auto-open browser
    )

    # Note: NiceGUI shows multiple URLs but only these work:
    # http://192.168.4.90:8080/app
    # http://192.168.64.1:8080/app
    # (Always use /app endpoint, not root)
