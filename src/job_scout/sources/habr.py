from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Dict, Iterable, List, Optional

import httpx

from job_scout.models import Vacancy
from job_scout.sources.hh import strip_html

logger = logging.getLogger(__name__)


def _parse_rss_date(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    try:
        return parsedate_to_datetime(raw.strip())
    except (TypeError, ValueError):
        return None


class HabrCareerSource:
    """Async client for the public Habr Career RSS feed (https://career.habr.com/vacancies/rss)."""

    RSS_URL = "https://career.habr.com/vacancies/rss"

    def __init__(
        self,
        *,
        per_query: int = 15,
        timeout_seconds: float = 15.0,
        user_agent: str = "job-scout-ai/0.1 (portfolio-project)",
    ) -> None:
        self.per_query = per_query
        self.timeout_seconds = timeout_seconds
        self.user_agent = user_agent

    async def fetch(self, queries: Iterable[str]) -> List[Vacancy]:
        headers = {"User-Agent": self.user_agent, "Accept": "application/xml, text/xml"}
        dedup: Dict[str, Vacancy] = {}

        async with httpx.AsyncClient(headers=headers, timeout=self.timeout_seconds) as client:
            for query in queries:
                try:
                    resp = await client.get(self.RSS_URL, params={"q": query, "with_salary": "false"})
                    resp.raise_for_status()
                    for v in self.parse_rss(resp.text)[: self.per_query]:
                        if v.id not in dedup:
                            dedup[v.id] = v
                except Exception as exc:
                    logger.warning("Failed to fetch Habr Career RSS for query=%r: %s", query, exc)

        return list(dedup.values())

    @staticmethod
    def parse_rss(xml_text: str) -> List[Vacancy]:
        root = ET.fromstring(xml_text)
        channel = root.find("channel")
        if channel is None:
            return []

        results: List[Vacancy] = []
        for item in channel.findall("item"):
            link = (item.findtext("link") or "").strip()
            guid = (item.findtext("guid") or link).strip()
            raw_title = (item.findtext("title") or "Untitled").strip()
            desc = strip_html(item.findtext("description"))
            pub_date = _parse_rss_date(item.findtext("pubDate"))
            author = (item.findtext("author") or "").strip()

            # Habr RSS titles often look like "Вакансия: Компания" or "Title (Company)"
            company = author or "Habr Career"
            title = raw_title
            if ": " in raw_title and not author:
                parts = raw_title.split(": ", 1)
                if len(parts[1]) <= 60:
                    title, company = parts[0].strip(), parts[1].strip()

            vid = f"habr-{guid.rstrip('/').split('/')[-1]}" if guid else f"habr-{abs(hash(raw_title))}"
            results.append(
                Vacancy(
                    id=vid,
                    source="career.habr.com",
                    title=title,
                    company=company,
                    url=link or "https://career.habr.com/vacancies",
                    description=desc,
                    snippet_requirement=desc[:300],
                    published_at=pub_date,
                )
            )
        return results
