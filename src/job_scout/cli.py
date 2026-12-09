from __future__ import annotations

import argparse
import asyncio
import json
import logging
from pathlib import Path
from typing import List, Optional

from job_scout.config import Settings, load_profile
from job_scout.llm.client import OpenAICompatibleClient
from job_scout.llm.scorer import LLMScorer, MockLLMScorer, ScorerProtocol
from job_scout.notifiers.telegram import TelegramNotifier
from job_scout.pipeline import JobScoutPipeline, render_markdown_report
from job_scout.sources.demo import DemoVacancySource
from job_scout.sources.habr import HabrCareerSource
from job_scout.sources.hh import HeadHunterSource
from job_scout.sources.remote import MultiSource, RemoteOKSource, RemotiveSource
from job_scout.storage.sqlite import VacancyRepository


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="job-scout",
        description="Two-stage AI job screener (HeadHunter API + DeepSeek/OpenAI-compatible LLM + Telegram).",
    )
    parser.add_argument("--env", type=Path, default=None, help="Optional path to .env file")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")

    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="Fetch, prefilter, score, and optionally notify")
    scan.add_argument(
        "--source",
        choices=["all", "habr", "remotive", "remoteok", "hh", "demo"],
        default="all",
        help="Vacancy source (default: all = Habr + Remotive + RemoteOK [+ HH if token set])",
    )
    scan.add_argument("--demo", action="store_true", help="Run offline on built-in demo vacancies")
    scan.add_argument("--mock-llm", action="store_true", help="Use offline deterministic mock scorer")
    scan.add_argument("--dry-run", action="store_true", help="Do not send Telegram notifications")
    scan.add_argument("--output", type=Path, default=None, help="Save digest report to a Markdown file")

    watch = sub.add_parser("watch", help="Run scan periodically in a loop (for 24/7 PC/Docker mode)")
    watch.add_argument(
        "--source",
        choices=["all", "habr", "remotive", "remoteok", "hh", "demo"],
        default="all",
        help="Vacancy source (default: all)",
    )
    watch.add_argument("--interval-minutes", type=int, default=120, help="Minutes between scans")
    watch.add_argument("--demo", action="store_true", help="Run offline on built-in demo vacancies")
    watch.add_argument("--mock-llm", action="store_true", help="Use offline deterministic mock scorer")
    watch.add_argument("--dry-run", action="store_true", help="Do not send Telegram notifications")
    watch.add_argument("--output", type=Path, default=Path("reports/latest.md"), help="Save latest digest")

    sub.add_parser("stats", help="Show SQLite screening statistics and top vacancies")
    return parser


async def _run_scan(args: argparse.Namespace, settings: Settings) -> int:
    profile = load_profile(settings.profile_path)
    repo = VacancyRepository(settings.db_path)

    source_name = "demo" if args.demo else getattr(args, "source", "all")
    if source_name == "demo":
        source = DemoVacancySource()
    elif source_name == "hh":
        source = HeadHunterSource(
            experience=settings.hh_experience,
            area=settings.hh_area,
            per_query=settings.hh_per_query,
            fetch_details=settings.hh_fetch_details,
            access_token=settings.hh_access_token,
        )
    elif source_name == "habr":
        source = HabrCareerSource(per_query=settings.hh_per_query)
    elif source_name == "remotive":
        source = RemotiveSource(limit=settings.hh_per_query)
    elif source_name == "remoteok":
        source = RemoteOKSource(limit=settings.hh_per_query)
    else:
        active_sources = [
            HabrCareerSource(per_query=settings.hh_per_query),
            RemotiveSource(limit=settings.hh_per_query),
            RemoteOKSource(limit=settings.hh_per_query),
        ]
        if settings.hh_access_token:
            active_sources.append(
                HeadHunterSource(
                    experience=settings.hh_experience,
                    area=settings.hh_area,
                    per_query=settings.hh_per_query,
                    fetch_details=settings.hh_fetch_details,
                    access_token=settings.hh_access_token,
                )
            )
        source = MultiSource(active_sources)

    scorer: ScorerProtocol
    if args.mock_llm or (args.demo and not settings.has_llm_credentials):
        scorer = MockLLMScorer()
    else:
        if not settings.has_llm_credentials:
            raise RuntimeError(
                "LLM_API_KEY is not configured. Set it in .env or run with --mock-llm / --demo."
            )
        client = OpenAICompatibleClient(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout_seconds=settings.llm_timeout_seconds,
        )
        scorer = LLMScorer(client)

    notifier = (
        TelegramNotifier(settings.telegram_bot_token, settings.telegram_chat_id)
        if settings.has_telegram_credentials
        else None
    )

    pipeline = JobScoutPipeline(
        source=source,
        scorer=scorer,
        repository=repo,
        profile=profile,
        min_notify_score=settings.min_notify_score,
        notifier=notifier,
    )

    summary = await pipeline.run(settings.hh_search_queries, dry_run=args.dry_run)
    report = render_markdown_report(summary)
    print(report)

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(report, encoding="utf-8")
        print(f"\nSaved report to {args.output}")

    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    settings = Settings.from_env(args.env)

    if args.command == "stats":
        repo = VacancyRepository(settings.db_path)
        print(json.dumps(repo.get_stats(), ensure_ascii=False, indent=2))
        return 0

    if args.command == "scan":
        return asyncio.run(_run_scan(args, settings))

    if args.command == "watch":
        async def _watch_loop() -> int:
            interval = max(1, int(args.interval_minutes)) * 60
            while True:
                try:
                    await _run_scan(args, settings)
                except Exception as exc:
                    logging.getLogger(__name__).exception("Watch scan iteration failed: %s", exc)
                await asyncio.sleep(interval)

        try:
            return asyncio.run(_watch_loop())
        except KeyboardInterrupt:
            return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
