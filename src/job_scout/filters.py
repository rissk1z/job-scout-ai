from __future__ import annotations

from job_scout.models import CandidateProfile, PrefilterResult, Vacancy


def prefilter_vacancy(vacancy: Vacancy, profile: CandidateProfile) -> PrefilterResult:
    """Cheap deterministic stage-1 filter to save LLM tokens on obvious mismatches."""
    title_lower = vacancy.title.lower()
    for kw in profile.exclude_title_keywords:
        token = kw.strip().lower()
        if token and token in title_lower:
            return PrefilterResult(passed=False, reason=f"excluded_title_keyword:{token}")

    body_lower = (
        f"{vacancy.snippet_requirement}\n{vacancy.snippet_responsibility}\n{vacancy.description}"
    ).lower()
    for kw in profile.exclude_description_keywords:
        token = kw.strip().lower()
        if token and token in body_lower:
            return PrefilterResult(passed=False, reason=f"excluded_description_keyword:{token}")

    if vacancy.experience and vacancy.experience in {"between3And6", "moreThan6"}:
        return PrefilterResult(passed=False, reason=f"experience_too_high:{vacancy.experience}")

    return PrefilterResult(passed=True, reason="ok")
