from __future__ import annotations

from job_scout.sources.habr import HabrCareerSource


def test_parse_habr_rss_extracts_vacancy_and_company() -> None:
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0">
      <channel>
        <item>
          <title>Junior Python Developer: Acme AI</title>
          <link>https://career.habr.com/vacancies/100012345</link>
          <guid>https://career.habr.com/vacancies/100012345</guid>
          <description>&lt;p&gt;Python, FastAPI, LLM API, pytest.&lt;/p&gt;</description>
          <pubDate>Wed, 09 Dec 2026 12:00:00 +0300</pubDate>
        </item>
      </channel>
    </rss>"""
    items = HabrCareerSource.parse_rss(xml)
    assert len(items) == 1
    assert items[0].id == "habr-100012345"
    assert items[0].title == "Junior Python Developer"
    assert items[0].company == "Acme AI"
    assert "FastAPI" in items[0].description
