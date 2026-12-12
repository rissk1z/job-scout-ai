from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Protocol

from job_scout.filters import prefilter_vacancy
from job_scout.llm.scorer import ScorerProtocol
from job_scout.models import CandidateProfile, ScreenedVacancy, Vacancy
from job_scout.notifiers.telegram import TelegramNotifier
from job_scout.storage.sqlite import VacancyRepository

logger = logging.getLogger(__name__)


class VacancySourceProtocol(Protocol):
    async def fetch(self, queries: Iterable[str]) -> List[Vacancy]:
        ...


@dataclass
class ScanSummary:
    fetched: int = 0
    skipped_seen: int = 0
    rejected_prefilter: int = 0
    scored: int = 0
    scoring_errors: int = 0
    notified: int = 0
    results: List[ScreenedVacancy] = field(default_factory=list)


class JobScoutPipeline:
    """Two-stage screening pipeline: Source -> Dedup -> Prefilter -> LLM -> SQLite -> Notifier."""

    def __init__(
        self,
        *,
        source: VacancySourceProtocol,
        scorer: ScorerProtocol,
        repository: VacancyRepository,
        profile: CandidateProfile,
        min_notify_score: int = 65,
        notifier: Optional[TelegramNotifier] = None,
    ) -> None:
        self.source = source
        self.scorer = scorer
        self.repository = repository
        self.profile = profile
        self.min_notify_score = min_notify_score
        self.notifier = notifier

    async def run(self, queries: Iterable[str], *, dry_run: bool = False) -> ScanSummary:
        summary = ScanSummary()
        vacancies = await self.source.fetch(queries)
        summary.fetched = len(vacancies)

        for vacancy in vacancies:
            if self.repository.has_seen(vacancy.id):
                if not dry_run and self.notifier is not None:
                    evaluation = self.repository.get_pending_evaluation(vacancy.id)
                    if evaluation is not None and evaluation.match_score >= self.min_notify_score and evaluation.verdict != "skip":
                        item = ScreenedVacancy(vacancy=vacancy, evaluation=evaluation, notified=False)
                        try:
                            await self.notifier.send(item)
                            self.repository.mark_notified(vacancy.id)
                            item.notified = True
                            summary.notified += 1
                        except Exception as exc:
                            logger.warning("Failed to retry Telegram alert for %s: %s", vacancy.id, exc)
                        summary.results.append(item)
                summary.skipped_seen += 1
                continue

            pre = prefilter_vacancy(vacancy, self.profile)
            if not pre.passed:
                summary.rejected_prefilter += 1
                self.repository.save_rejected(vacancy, pre.reason)
                continue

            try:
                evaluation = await self.scorer.score(vacancy, self.profile)
            except Exception as exc:
                summary.scoring_errors += 1
                logger.warning("Failed to score vacancy %s: %s", vacancy.id, exc)
                continue

            summary.scored += 1
            item = ScreenedVacancy(vacancy=vacancy, evaluation=evaluation, notified=False)

            should_notify = (
                not dry_run
                and self.notifier is not None
                and evaluation.match_score >= self.min_notify_score
                and evaluation.verdict != "skip"
            )

            self.repository.save_evaluated(vacancy, evaluation, notified=False)

            if should_notify and self.notifier is not None:
                try:
                    await self.notifier.send(item)
                    self.repository.mark_notified(vacancy.id)
                    item.notified = True
                    summary.notified += 1
                except Exception as exc:
                    logger.warning("Failed to send Telegram alert for %s: %s", vacancy.id, exc)

            summary.results.append(item)

        summary.results.sort(key=lambda x: x.evaluation.match_score, reverse=True)
        return summary


def render_markdown_report(summary: ScanSummary) -> str:
    lines = [
        "# Job Scout AI — Digest Report",
        "",
        f"- Fetched: **{summary.fetched}**",
        f"- Skipped (already seen): **{summary.skipped_seen}**",
        f"- Rejected by stage-1 prefilter: **{summary.rejected_prefilter}**",
        f"- Scored by LLM: **{summary.scored}** (errors: {summary.scoring_errors})",
        f"- Sent to Telegram: **{summary.notified}**",
        "",
    ]
    if not summary.results:
        lines.append("_No new vacancies scored in this run._")
        return "\n".join(lines)

    for item in summary.results:
        v = item.vacancy
        ev = item.evaluation
        lines.extend(
            [
                f"## [{ev.match_score}/100 | {ev.verdict}] {v.title} — {v.company}",
                f"- URL: {v.url}",
                f"- Salary / Location: {v.salary_text or 'N/A'} | {v.area or 'N/A'}",
                f"- Why it fits: {'; '.join(ev.reasons_for) or '—'}",
                f"- Risks: {'; '.join(ev.risks) or '—'}",
                "",
            ]
        )
        if ev.cover_letter_draft:
            lines.extend(
                [
                    "**Cover letter draft:**",
                    f"> {ev.cover_letter_draft}",
                    "",
                ]
            )
    return "\n".join(lines)
