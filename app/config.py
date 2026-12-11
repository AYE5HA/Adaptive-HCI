"""Environment-backed application settings."""

from functools import lru_cache
import os
from pathlib import Path
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env", override=False)


class Settings:
    """Small settings object with safe mock defaults."""

    def __init__(self) -> None:
        self.provider = os.getenv("LLM_PROVIDER", "mock").strip().lower()
        self.gemini_api_key = os.getenv("GEMINI_API_KEY", "")
        self.gemini_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
        self.database_path = Path(os.getenv("DATABASE_PATH", str(ROOT / "data" / "adaptive_hci.sqlite3")))
        self.research_export_token = os.getenv("RESEARCH_EXPORT_TOKEN", "").strip()
        self.app_version = os.getenv("APP_VERSION", "unversioned").strip() or "unversioned"
        self.gemini_judge_model = os.getenv("GEMINI_JUDGE_MODEL", "").strip()

    @property
    def mock_mode(self) -> bool:
        return self.provider == "mock"


@lru_cache
def get_settings() -> Settings:
    return Settings()