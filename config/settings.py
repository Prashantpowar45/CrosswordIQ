from dataclasses import dataclass
import os

@dataclass(frozen=True)
class Settings:
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    newsapi_key: str = os.getenv("NEWSAPI_KEY", "")
    language: str = os.getenv("NEWS_LANGUAGE", "en")
    country: str = os.getenv("NEWS_COUNTRY", "in")
    grid_size: int = 9
    word_count: int = 8

settings = Settings()
