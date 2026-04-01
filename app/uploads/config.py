"""Application configuration — loaded from environment variables / .env file."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=True)

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("DATA_DIR", BASE_DIR / "data"))
EXPORT_DIR = Path(os.getenv("EXPORT_DIR", BASE_DIR / "data" / "exports"))
DB_PATH = Path(os.getenv("DB_PATH", BASE_DIR / "data" / "patients.db"))
PAGE_IMAGES_DIR = Path(os.getenv("PAGE_IMAGES_DIR", BASE_DIR / "data" / "page_images"))
TEMPLATE_DIR = BASE_DIR / "templates"

# Ensure directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
EXPORT_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
PAGE_IMAGES_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------
APP_HOST: str = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT: int = int(os.getenv("APP_PORT", "8090"))
APP_SECRET: str = os.getenv("APP_SECRET", "change-me")

# ---------------------------------------------------------------------------
# Extensions etc
# ---------------------------------------------------------------------------
SUPPORTED_EXTENSIONS: tuple[str, ...] = (".pdf", ".csv", ".md", ".qmd", ".txt")
TREE_POLL_INTERVAL: int = 5  # seconds
TREE_POLL_TIMEOUT: int = 900  # seconds
PAGE_IMAGE_ZOOM: float = 2.0  # PyMuPDF render zoom (2x for quality)


# ---------------------------------------------------------------------------
# Privacy / processing mode
# ---------------------------------------------------------------------------
PHI_LOCAL_ONLY: bool = os.getenv("PHI_LOCAL_ONLY", "true").lower() == "true"

# # When true, ALL supported uploads are parsed locally, including PDFs.
# LOCAL_ONLY_EXTENSIONS: tuple[str, ...] = (".pdf", ".csv", ".md", ".qmd", ".txt")

# ---------------------------------------------------------------------------
# API Keys / Providers
# ---------------------------------------------------------------------------
PAGEINDEX_API_KEY: str = os.getenv("PAGEINDEX_API_KEY", "")

LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "ollama").lower()

ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL: str = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")

OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-5.2")
OPENAI_BASE_URL: str | None = os.getenv("OPENAI_BASE_URL", None)

OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct")
OLLAMA_NUM_CTX: int = int(os.getenv("OLLAMA_NUM_CTX", "8192"))
OLLAMA_NUM_PREDICT: int = int(os.getenv("OLLAMA_NUM_PREDICT", "700"))
OLLAMA_TEMPERATURE: float = float(os.getenv("OLLAMA_TEMPERATURE", "0"))

# LM Studio (OpenAI-compatible local inference)
LM_STUDIO_BASE_URL: str = os.getenv("LM_STUDIO_BASE_URL", "http://localhost:1234/v1")
LM_STUDIO_MODEL: str = os.getenv("LM_STUDIO_MODEL", "")  # Leave empty to use server default
LM_STUDIO_API_KEY: str = os.getenv("LM_STUDIO_API_KEY", "not-needed")  # LM Studio doesn't require auth
