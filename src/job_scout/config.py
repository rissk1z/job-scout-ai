from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv

from job_scout.models import CandidateProfile


def _parse_bool(raw: str, default: bool = False) -> bool:
    if not raw:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_api_key: str = ""
    llm_model: str = "deepseek-chat"
    llm_timeout_seconds: float = 30.0

    hh_search_queries: List[str] = field(
        default_factory=lambda: [
            "AI автоматизация",
            "Python стажер",
            "LLM Python",
            "Telegram бот Python",
        ]
    )
    hh_experience: Optional[str] = "noExperience"
    hh_per_query: int = 15
    hh_area: Optional[str] = "113"
    hh_fetch_details: bool = True
    hh_access_token: str = ""

    min_notify_score: int = 65
    profile_path: Path = Path("profile.example.json")
    db_path: Path = Path("data/job_scout.sqlite3")

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    @property
    def has_llm_credentials(self) -> bool:
        key = self.llm_api_key.strip()
        return bool(key and key != "your_deepseek_api_key_here")

    @property
    def has_telegram_credentials(self) -> bool:
        return bool(self.telegram_bot_token.strip() and self.telegram_chat_id.strip())

    @classmethod
    def from_env(cls, env_file: Optional[Path] = None) -> "Settings":
        if env_file is not None:
            load_dotenv(env_file, override=False)
        else:
            load_dotenv(override=False)

        raw_queries = os.getenv(
            "HH_SEARCH_QUERIES",
            "AI автоматизация,Python стажер,LLM Python,Telegram бот Python",
        )
        queries = [q.strip() for q in raw_queries.split(",") if q.strip()]

        exp = os.getenv("HH_EXPERIENCE", "noExperience").strip() or None
        area = os.getenv("HH_AREA", "113").strip() or None

        return cls(
            llm_base_url=os.getenv("LLM_BASE_URL", "https://api.deepseek.com/v1").strip(),
            llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
            llm_model=os.getenv("LLM_MODEL", "deepseek-chat").strip(),
            llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "30")),
            hh_search_queries=queries,
            hh_experience=exp,
            hh_per_query=int(os.getenv("HH_PER_QUERY", "15")),
            hh_area=area,
            hh_fetch_details=_parse_bool(os.getenv("HH_FETCH_DETAILS", "true"), True),
            hh_access_token=os.getenv("HH_ACCESS_TOKEN", "").strip(),
            min_notify_score=int(os.getenv("MIN_NOTIFY_SCORE", "65")),
            profile_path=Path(os.getenv("PROFILE_PATH", "profile.example.json")),
            db_path=Path(os.getenv("DB_PATH", "data/job_scout.sqlite3")),
            telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID", "").strip(),
        )


def load_profile(path: Path) -> CandidateProfile:
    data = json.loads(path.read_text(encoding="utf-8"))
    return CandidateProfile.model_validate(data)
