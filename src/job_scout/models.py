from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class CandidateProfile(BaseModel):
    candidate_name: str
    summary: str
    skills: List[str] = Field(default_factory=list)
    flagship_project: str = ""
    preferences: Dict[str, object] = Field(default_factory=dict)
    exclude_title_keywords: List[str] = Field(default_factory=list)
    exclude_description_keywords: List[str] = Field(default_factory=list)


class Vacancy(BaseModel):
    id: str
    source: str = "hh.ru"
    title: str
    company: str
    url: str
    area: Optional[str] = None
    experience: Optional[str] = None
    schedule: Optional[str] = None
    salary_text: Optional[str] = None
    snippet_requirement: str = ""
    snippet_responsibility: str = ""
    description: str = ""
    key_skills: List[str] = Field(default_factory=list)
    published_at: Optional[datetime] = None

    @property
    def combined_text(self) -> str:
        parts = [
            self.title,
            self.company,
            self.snippet_requirement,
            self.snippet_responsibility,
            self.description,
            " ".join(self.key_skills),
        ]
        return "\n".join(p for p in parts if p).strip()


class PrefilterResult(BaseModel):
    passed: bool
    reason: str = "ok"


class VacancyEvaluation(BaseModel):
    match_score: int = Field(ge=0, le=100)
    verdict: Literal["strong_match", "worth_trying", "skip"]
    reasons_for: List[str] = Field(default_factory=list, max_length=5)
    risks: List[str] = Field(default_factory=list, max_length=5)
    cover_letter_draft: str = ""


class ScreenedVacancy(BaseModel):
    vacancy: Vacancy
    evaluation: VacancyEvaluation
    notified: bool = False
