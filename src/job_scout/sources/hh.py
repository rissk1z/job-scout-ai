from __future__ import annotations

import asyncio
import html
import logging
import re
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional

import httpx

from job_scout.models import Vacancy

logger = logging.getLogger(__name__)

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def strip_html(raw: Optional[str]) -> str:
    if not raw:
        return ""
    text = html.unescape(_TAG_RE.sub(" ", raw))
    return _WS_RE.sub(" ", text).strip()


def format_salary(salary: Optional[Dict[str, Any]]) -> Optional[str]:
    if not salary:
        return None
    s_from = salary.get("from")
    s_to = salary.get("to")
    curr = salary.get("currency", "")
    parts: List[str] = []
    if s_from is not None:
        parts.append(f"от {s_from}")
    if s_to is not None:
        parts.append(f"до {s_to}")
    if not parts:
        return None
    return f"{' '.join(parts)} {curr}".strip()


def parse_hh_datetime(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    try:
        # hh.ru format: 2026-12-08T12:34:56+0300 -> normalize timezone colon for Python 3.9
        if len(raw) >= 5 and (raw[-5] in "+-") and ":" not in raw[-5:]:
            raw = f"{raw[:-2]}:{raw[-2:]}"
        return datetime.fromisoformat(raw)
    except ValueError:
        return None


class HeadHunterSource:
    """Async client for the public HeadHunter vacancies API (https://api.hh.ru)."""

    BASE_URL = "https://api.hh.ru"

    def __init__(
        self,
        *,
        experience: Optional[str] = "noExperience",
        area: Optional[str] = "113",
        per_query: int = 15,
        fetch_details: bool = True,
        timeout_seconds: float = 15.0,
        access_token: str = "",
        user_agent: str = "job-scout-ai/0.1 (portfolio-project)",
    ) -> None:
        self.experience = experience
        self.area = area
        self.per_query = per_query
        self.fetch_details = fetch_details
        self.timeout_seconds = timeout_seconds
        self.access_token = access_token.strip()
        self.user_agent = user_agent

    async def fetch(self, queries: Iterable[str]) -> List[Vacancy]:
        headers = {"User-Agent": self.user_agent, "Accept": "application/json"}
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"
        dedup: Dict[str, Vacancy] = {}

        async with httpx.AsyncClient(
            base_url=self.BASE_URL,
            headers=headers,
            timeout=self.timeout_seconds,
        ) as client:
            for query in queries:
                items = await self._search_query(client, query)
                for item in items:
                    vid = str(item.get("id", "")).strip()
                    if not vid or vid in dedup:
                        continue
                    vacancy = self._parse_summary_item(item)
                    dedup[vid] = vacancy

            vacancies = list(dedup.values())
            if self.fetch_details and vacancies:
                await self._enrich_descriptions(client, vacancies)

        return vacancies

    async def _search_query(self, client: httpx.AsyncClient, query: str) -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {
            "text": query,
            "per_page": min(max(self.per_query, 1), 100),
            "order_by": "publication_time",
        }
        if self.experience:
            params["experience"] = self.experience
        if self.area:
            params["area"] = self.area

        try:
            resp = await client.get("/vacancies", params=params)
            resp.raise_for_status()
            payload = resp.json()
            return list(payload.get("items", []))
        except Exception as exc:
            logger.warning("Failed to search hh.ru for query=%r: %s", query, exc)
            return []

    async def _enrich_descriptions(
        self, client: httpx.AsyncClient, vacancies: List[Vacancy]
    ) -> None:
        sem = asyncio.Semaphore(5)

        async def _load_one(vacancy: Vacancy) -> None:
            async with sem:
                try:
                    resp = await client.get(f"/vacancies/{vacancy.id}")
                    resp.raise_for_status()
                    data = resp.json()
                    vacancy.description = strip_html(data.get("description"))
                    skills = data.get("key_skills") or []
                    vacancy.key_skills = [
                        str(s["name"]).strip()
                        for s in skills
                        if isinstance(s, dict) and s.get("name")
                    ]
                    exp_obj = data.get("experience") or {}
                    if isinstance(exp_obj, dict) and exp_obj.get("id"):
                        vacancy.experience = str(exp_obj["id"])
                except Exception as exc:
                    logger.debug("Could not fetch details for hh vacancy %s: %s", vacancy.id, exc)

        await asyncio.gather(*(_load_one(v) for v in vacancies))

    @staticmethod
    def _parse_summary_item(item: Dict[str, Any]) -> Vacancy:
        employer = item.get("employer") or {}
        area = item.get("area") or {}
        snippet = item.get("snippet") or {}
        experience = item.get("experience") or {}
        schedule = item.get("schedule") or {}

        return Vacancy(
            id=str(item["id"]),
            source="hh.ru",
            title=str(item.get("name") or "Untitled"),
            company=str(employer.get("name") or "Unknown company"),
            url=str(item.get("alternate_url") or f"https://hh.ru/vacancy/{item['id']}"),
            area=area.get("name"),
            experience=experience.get("id") if isinstance(experience, dict) else None,
            schedule=schedule.get("name") if isinstance(schedule, dict) else None,
            salary_text=format_salary(item.get("salary")),
            snippet_requirement=strip_html(snippet.get("requirement")),
            snippet_responsibility=strip_html(snippet.get("responsibility")),
            published_at=parse_hh_datetime(item.get("published_at")),
        )
