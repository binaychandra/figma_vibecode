from functools import lru_cache
from pathlib import Path
import os

from dotenv import load_dotenv
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings


BACKEND_DIR = Path(__file__).resolve().parents[1]
BACKEND_ENV_FILE = BACKEND_DIR / ".env"
load_dotenv(dotenv_path=BACKEND_ENV_FILE)


class Settings(BaseSettings):
    # Azure OpenAI
    azure_openai_api_key: str = ""
    azure_openai_endpoint: str = ""
    azure_openai_deployment: str = "gpt-5"
    azure_openai_api_version: str = "2024-12-01-preview"
    
    # OpenRouter
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "")
    openrouter_model: str = "deepseek/deepseek-v4.1-flash-1017"

    # E2B
    e2b_api_key: str = os.getenv("E2B_API_KEY", "")

    # Tavily
    tavily_api_key: str = ""

    # Figma
    figma_access_token: str = os.getenv("FIGMA_ACCESS_TOKEN", "")

    # App
    frontend_url: str = "http://localhost:3000"
    sandbox_timeout_seconds: int = 1800  # 30 min max sandbox lifetime
    sandbox_idle_timeout_seconds: int = 900  # 15 min inactivity → kill


@lru_cache
def get_settings() -> Settings:
    return Settings()
