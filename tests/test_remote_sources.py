from __future__ import annotations

from job_scout.sources.remote import RemoteOKSource, RemotiveSource


def test_parse_remotive_jobs_filters_by_query() -> None:
    jobs = [
        {
            "id": 101,
            "title": "Junior Python AI Engineer",
            "company_name": "AutoFlow",
            "url": "https://remotive.com/remote-jobs/101",
            "candidate_required_location": "Worldwide",
            "job_type": "full_time",
            "salary": "$40k",
            "tags": ["python", "llm"],
            "description": "<p>Build LLM automation pipelines in Python.</p>",
            "publication_date": "2026-12-09T10:00:00",
        },
        {
            "id": 102,
            "title": "Ruby on Rails Architect",
            "company_name": "OtherCo",
            "url": "https://remotive.com/remote-jobs/102",
            "tags": ["ruby"],
            "description": "<p>Legacy Rails monolith.</p>",
        },
    ]
    res = RemotiveSource.parse_jobs(jobs, ["python", "llm"])
    assert len(res) == 1
    assert res[0].id == "remotive-101"
    assert res[0].company == "AutoFlow"


def test_parse_remoteok_jobs_filters_and_formats_salary() -> None:
    items = [
        {"legal": "RemoteOK API notice"},
        {
            "id": "555",
            "position": "AI Automation Specialist (Python)",
            "company": "BotWorks",
            "url": "https://remoteok.com/remote-jobs/555",
            "location": "Worldwide",
            "salary_min": 50000,
            "salary_max": 70000,
            "tags": ["python", "ai"],
            "description": "<p>Telegram bots and LLM agents.</p>",
            "date": "2026-12-09T09:00:00+00:00",
        },
    ]
    res = RemoteOKSource.parse_jobs(items, ["python", "ai"])
    assert len(res) == 1
    assert res[0].id == "remoteok-555"
    assert res[0].salary_text == "$50000 - $70000 / yr"
