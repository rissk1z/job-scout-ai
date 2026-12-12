from __future__ import annotations

from pathlib import Path
from typing import List

import pytest

from job_scout.llm.scorer import MockLLMScorer
from job_scout.models import CandidateProfile, ScreenedVacancy
from job_scout.notifiers.telegram import format_telegram_message
from job_scout.pipeline import JobScoutPipeline, render_markdown_report
from job_scout.sources.demo import DemoVacancySource
from job_scout.storage.sqlite import VacancyRepository


class DummyNotifier:
    def __init__(self) -> None:
        self.sent: List[ScreenedVacancy] = []

    async def send(self, item: ScreenedVacancy) -> None:
        self.sent.append(item)


class FailsOnceNotifier(DummyNotifier):
    def __init__(self) -> None:
        super().__init__()
        self.failed = False

    async def send(self, item: ScreenedVacancy) -> None:
        if not self.failed:
            self.failed = True
            raise RuntimeError("Telegram temporarily unavailable")
        await super().send(item)


@pytest.mark.asyncio
async def test_pipeline_end_to_end_and_deduplication(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite3"
    repo = VacancyRepository(db_path)
    profile = CandidateProfile(
        candidate_name="Dmitry",
        summary="1st-year student, Python + LLM",
        exclude_title_keywords=["senior"],
        exclude_description_keywords=["от 4 лет"],
    )
    notifier = DummyNotifier()
    pipeline = JobScoutPipeline(
        source=DemoVacancySource(),
        scorer=MockLLMScorer(),
        repository=repo,
        profile=profile,
        min_notify_score=65,
        notifier=notifier,  # type: ignore[arg-type]
    )

    first = await pipeline.run(["Python"])
    assert first.fetched == 4
    assert first.rejected_prefilter == 1  # Senior Python vacancy filtered before LLM
    assert first.scored == 3
    assert first.notified == 2  # Two relevant Python/AI vacancies exceed threshold
    assert len(notifier.sent) == 2

    # Verify Telegram message escaping & formatting
    msg = format_telegram_message(notifier.sent[0])
    assert "<b>" in msg
    assert "Открыть вакансию" in msg

    # Verify Markdown report rendering
    md = render_markdown_report(first)
    assert "Job Scout AI — Digest Report" in md
    assert "FlowCraft Labs" in md

    # Second run on same dataset must deduplicate everything via SQLite
    second = await pipeline.run(["Python"])
    assert second.fetched == 4
    assert second.skipped_seen == 4
    assert second.scored == 0
    assert second.notified == 0

    stats = repo.get_stats()
    assert stats["total"] == 4
    assert stats["passed_prefilter"] == 3
    assert stats["notified"] == 2


@pytest.mark.asyncio
async def test_failed_notification_is_retried_without_rescoring(tmp_path: Path) -> None:
    repo = VacancyRepository(tmp_path / "retry.sqlite3")
    notifier = FailsOnceNotifier()
    pipeline = JobScoutPipeline(
        source=DemoVacancySource(),
        scorer=MockLLMScorer(),
        repository=repo,
        profile=CandidateProfile(candidate_name="Dmitry", summary="Python + LLM"),
        min_notify_score=65,
        notifier=notifier,  # type: ignore[arg-type]
    )

    first = await pipeline.run(["Python"])
    assert first.notified == 1
    assert repo.get_stats()["notified"] == 1

    second = await pipeline.run(["Python"])
    assert second.scored == 0
    assert second.notified == 1
    assert len(notifier.sent) == 2
    assert repo.get_stats()["notified"] == 2

    third = await pipeline.run(["Python"])
    assert third.notified == 0
