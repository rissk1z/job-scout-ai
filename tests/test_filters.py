from __future__ import annotations

from job_scout.filters import prefilter_vacancy
from job_scout.models import CandidateProfile, Vacancy


def _profile() -> CandidateProfile:
    return CandidateProfile(
        candidate_name="Test",
        summary="Junior Python",
        exclude_title_keywords=["senior", "lead", "1с"],
        exclude_description_keywords=["от 3 лет", "5+ years"],
    )


def test_prefilter_rejects_senior_title() -> None:
    vacancy = Vacancy(
        id="1",
        title="Senior Python Engineer",
        company="Corp",
        url="https://hh.ru/vacancy/1",
    )
    res = prefilter_vacancy(vacancy, _profile())
    assert not res.passed
    assert res.reason == "excluded_title_keyword:senior"


def test_prefilter_rejects_high_experience_requirement_in_description() -> None:
    vacancy = Vacancy(
        id="2",
        title="Python Developer",
        company="Corp",
        url="https://hh.ru/vacancy/2",
        description="Нужен коммерческий опыт от 3 лет в продакшне.",
    )
    res = prefilter_vacancy(vacancy, _profile())
    assert not res.passed
    assert "excluded_description_keyword" in res.reason


def test_prefilter_rejects_hh_experience_bucket() -> None:
    vacancy = Vacancy(
        id="3",
        title="Python Developer",
        company="Corp",
        url="https://hh.ru/vacancy/3",
        experience="between3And6",
    )
    res = prefilter_vacancy(vacancy, _profile())
    assert not res.passed
    assert res.reason == "experience_too_high:between3And6"


def test_prefilter_allows_matching_junior_vacancy() -> None:
    vacancy = Vacancy(
        id="4",
        title="Стажёр Python / AI Automation",
        company="Startup",
        url="https://hh.ru/vacancy/4",
        experience="noExperience",
        description="Гибкий график для студентов, Python + LLM API.",
    )
    res = prefilter_vacancy(vacancy, _profile())
    assert res.passed
    assert res.reason == "ok"
