from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any, Dict, Iterable, List, Sequence

import httpx

from job_scout.models import Vacancy
from job_scout.sources.hh import strip_html

logger = logging.getLogger(__name__)


def _matches_queries(vacancy: Vacancy, query_tokens: Sequence[str]) -> bool:
    if not query_tokens:
        return True
    haystack = vacancy.combined_text.lower()
    return any(tok in haystack for tok in query_tokens)


def _normalize_query_tokens(queries: Iterable[str]) -> List[str]:
    tokens: List[str] = []
    for q in queries:
        for part in q.lower().split():
            if len(part) >= 2 and part not in tokens:
                tokens.append(part)
    return tokens


def _parse_iso_dt(raw: Any) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


class RemotiveSource:
    """Async client for the public Remotive remote-jobs JSON API."""

    API_URL = "https://remotive.com/api/remote-jobs"

    def __init__(self, *, limit: int = 30, timeout_seconds: float = 15.0) -> None:
        self.limit = limit
        self.timeout_seconds = timeout_seconds

    async def fetch(self, queries: Iterable[str]) -> List[Vacancy]:
        tokens = _normalize_query_tokens(queries)
        headers = {"User-Agent": "job-scout-ai/0.1 (portfolio-project)"}
        try:
            async with httpx.AsyncClient(headers=headers, timeout=self.timeout_seconds) as client:
                resp = await client.get(self.API_URL, params={"category": "software-dev", "limit": 60})
                resp.raise_for_status()
                payload = resp.json()
        except Exception as exc:
            logger.warning("Failed to fetch Remotive jobs: %s", exc)
            return []

        return self.parse_jobs(payload.get("jobs") or [], tokens, limit=self.limit)

    @staticmethod
    def parse_jobs(
        jobs: Sequence[Dict[str, Any]], query_tokens: Sequence[str], *, limit: int = 30
    ) -> List[Vacancy]:
        out: List[Vacancy] = []
        for item in jobs:
            vid = str(item.get("id") or "").strip()
            if not vid:
                continue
            desc = strip_html(item.get("description"))
            tags = [str(t).strip() for t in (item.get("tags") or []) if t]
            v = Vacancy(
                id=f"remotive-{vid}",
                source="remotive.com",
                title=str(item.get("title") or "Untitled"),
                company=str(item.get("company_name") or "Unknown"),
                url=str(item.get("url") or "https://remotive.com"),
                area=str(item.get("candidate_required_location") or "Remote"),
                schedule=str(item.get("job_type") or "Remote"),
                salary_text=(str(item.get("salary")).strip() or None) if item.get("salary") else None,
                description=desc,
                snippet_requirement=desc[:300],
                key_skills=tags[:10],
                published_at=_parse_iso_dt(item.get("publication_date")),
            )
            if _matches_queries(v, query_tokens):
                out.append(v)
                if len(out) >= limit:
                    break
        return out


class RemoteOKSource:
    """Async client for the public RemoteOK JSON API."""

    API_URL = "https://remoteok.com/api"

    def __init__(self, *, limit: int = 30, timeout_seconds: float = 15.0) -> None:
        self.limit = limit
        self.timeout_seconds = timeout_seconds

    async def fetch(self, queries: Iterable[str]) -> List[Vacancy]:
        tokens = _normalize_query_tokens(queries)
        headers = {"User-Agent": "job-scout-ai/0.1 (portfolio-project)"}
        try:
            async with httpx.AsyncClient(headers=headers, timeout=self.timeout_seconds) as client:
                resp = await client.get(self.API_URL)
                resp.raise_for_status()
                payload = resp.json()
        except Exception as exc:
            logger.warning("Failed to fetch RemoteOK jobs: %s", exc)
            return []

        if not isinstance(payload, list):
            return []
        return self.parse_jobs(payload, tokens, limit=self.limit)

    @staticmethod
    def parse_jobs(
        items: Sequence[Any], query_tokens: Sequence[str], *, limit: int = 30
    ) -> List[Vacancy]:
        out: List[Vacancy] = []
        for item in items:
            if not isinstance(item, dict) or not item.get("id") or not item.get("position"):
                continue
            vid = str(item["id"]).strip()
            desc = strip_html(item.get("description"))
            tags = [str(t).strip() for t in (item.get("tags") or []) if t]
            s_min, s_max = item.get("salary_min"), item.get("salary_max")
            salary_text = None
            if s_min or s_max:
                salary_text = f"${s_min or '?'} - ${s_max or '?'} / yr"
            v = Vacancy(
                id=f"remoteok-{vid}",
                source="remoteok.com",
                title=str(item.get("position") or "Untitled"),
                company=str(item.get("company") or "Unknown"),
                url=str(item.get("url") or "https://remoteok.com"),
                area=str(item.get("location") or "Remote"),
                schedule="Remote",
                salary_text=salary_text,
                description=desc,
                snippet_requirement=desc[:300],
                key_skills=tags[:10],
                published_at=_parse_iso_dt(item.get("date")),
            )
            if _matches_queries(v, query_tokens):
                out.append(v)
                if len(out) >= limit:
                    break
        return out


class MultiSource:
    """Aggregates multiple vacancy sources concurrently with deduplication."""

    def __init__(self, sources: Sequence[Any]) -> None:
        self.sources = list(sources)

    async def fetch(self, queries: Iterable[str]) -> List[Vacancy]:
        query_list = list(queries)
        batches = await asyncio.gather(
            *(src.fetch(query_list) for src in self.sources),
            return_exceptions=True,
        )
        dedup: Dict[str, Vacancy] = {}
        for batch in batches:
            if isinstance(batch, Exception):
                logger.warning("One source failed in MultiSource: %s", batch)
                continue
            for v in batch:
                if v.id not in dedup:
                    dedup[v.id] = v
        return list(dedup.values())
