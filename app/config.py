"""
Configuration management for ChatIndex backend.
Loads configuration from environment variables and provides defaults.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Base directories
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
EXPORT_DIR = BASE_DIR / "exports"
DB_PATH = BASE_DIR / "chat_index.db"

# Server configuration
APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT = int(os.getenv("APP_PORT", 8080))
DEBUG = os.getenv("DEBUG", "false").lower() == "true"

# Supported file extensions
SUPPORTED_EXTENSIONS = {".pdf", ".csv", ".md", ".qmd", ".txt", ".json"}

# Anthropic configuration
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")

# OpenAI configuration
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")

# Ollama configuration
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct")
OLLAMA_NUM_CTX = int(os.getenv("OLLAMA_NUM_CTX", 4096))
OLLAMA_NUM_PREDICT = int(os.getenv("OLLAMA_NUM_PREDICT", 2048))
OLLAMA_TEMPERATURE = float(os.getenv("OLLAMA_TEMPERATURE", 0.7))

# LM Studio configuration
LM_STUDIO_BASE_URL = os.getenv("LM_STUDIO_BASE_URL", "http://localhost:1234/v1")
LM_STUDIO_MODEL = os.getenv("LM_STUDIO_MODEL", "local-model")
LM_STUDIO_API_KEY = os.getenv("LM_STUDIO_API_KEY", "not-needed")

# Local-only PHI configuration
PHI_LOCAL_ONLY = os.getenv("PHI_LOCAL_ONLY", "true").lower() == "true"


def _default_provider() -> str:
    """Prefer a configured hosted provider before falling back to local runtimes."""
    if OPENAI_API_KEY and OPENAI_API_KEY != "your-openai-key":
        return "openai"
    if ANTHROPIC_API_KEY and ANTHROPIC_API_KEY != "your-anthropic-key":
        return "anthropic"
    return "ollama"


# LLM Provider configuration
LLM_PROVIDER = os.getenv("LLM_PROVIDER", _default_provider()).lower()


def get_llm_config() -> dict:
    """Get current LLM provider configuration as a dictionary."""
    config = {
        "provider": LLM_PROVIDER,
        "anthropic": {
            "model": ANTHROPIC_MODEL,
            "has_api_key": bool(ANTHROPIC_API_KEY)
        },
        "openai": {
            "model": OPENAI_MODEL,
            "base_url": OPENAI_BASE_URL,
            "has_api_key": bool(OPENAI_API_KEY)
        },
        "ollama": {
            "base_url": OLLAMA_BASE_URL,
            "model": OLLAMA_MODEL,
            "num_ctx": OLLAMA_NUM_CTX,
            "num_predict": OLLAMA_NUM_PREDICT,
            "temperature": OLLAMA_TEMPERATURE
        },
        "lm_studio": {
            "base_url": LM_STUDIO_BASE_URL,
            "model": LM_STUDIO_MODEL,
            "has_api_key": bool(LM_STUDIO_API_KEY)
        },
        "phi_local_only": PHI_LOCAL_ONLY
    }
    return config


def ensure_directories():
    """Create necessary directories if they don't exist."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
