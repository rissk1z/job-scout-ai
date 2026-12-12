from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from job_scout.models import Vacancy, VacancyEvaluation


class VacancyRepository:
    """SQLite (WAL mode) store for vacancy deduplication, evaluations, and delivery tracking."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS vacancies (
                    id TEXT PRIMARY KEY,
                    source TEXT NOT NULL,
                    title TEXT NOT NULL,
                    company TEXT NOT NULL,
                    url TEXT NOT NULL,
                    salary_text TEXT,
                    prefilter_passed INTEGER NOT NULL,
                    prefilter_reason TEXT NOT NULL,
                    match_score INTEGER,
                    verdict TEXT,
                    evaluation_json TEXT,
                    notified INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                )
                """
            )

    def has_seen(self, vacancy_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT 1 FROM vacancies WHERE id = ?", (vacancy_id,)).fetchone()
            return row is not None

    def get_pending_evaluation(self, vacancy_id: str) -> Optional[VacancyEvaluation]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT evaluation_json FROM vacancies WHERE id = ? AND prefilter_passed = 1 AND notified = 0",
                (vacancy_id,),
            ).fetchone()
        if row is None or row["evaluation_json"] is None:
            return None
        return VacancyEvaluation.model_validate_json(row["evaluation_json"])

    def save_rejected(self, vacancy: Vacancy, reason: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO vacancies (
                    id, source, title, company, url, salary_text,
                    prefilter_passed, prefilter_reason, notified, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, 0, ?)
                """,
                (
                    vacancy.id,
                    vacancy.source,
                    vacancy.title,
                    vacancy.company,
                    vacancy.url,
                    vacancy.salary_text,
                    reason,
                    now,
                ),
            )

    def save_evaluated(
        self,
        vacancy: Vacancy,
        evaluation: VacancyEvaluation,
        *,
        notified: bool = False,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO vacancies (
                    id, source, title, company, url, salary_text,
                    prefilter_passed, prefilter_reason,
                    match_score, verdict, evaluation_json, notified, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, 1, 'ok', ?, ?, ?, ?, ?)
                """,
                (
                    vacancy.id,
                    vacancy.source,
                    vacancy.title,
                    vacancy.company,
                    vacancy.url,
                    vacancy.salary_text,
                    evaluation.match_score,
                    evaluation.verdict,
                    evaluation.model_dump_json(),
                    int(notified),
                    now,
                ),
            )

    def mark_notified(self, vacancy_id: str) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE vacancies SET notified = 1 WHERE id = ?", (vacancy_id,))

    def get_stats(self) -> Dict[str, object]:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN prefilter_passed = 1 THEN 1 ELSE 0 END) AS passed_prefilter,
                    SUM(CASE WHEN notified = 1 THEN 1 ELSE 0 END) AS notified,
                    AVG(match_score) AS avg_score
                FROM vacancies
                """
            ).fetchone()
            top_rows = conn.execute(
                """
                SELECT id, title, company, url, match_score, verdict
                FROM vacancies
                WHERE match_score IS NOT NULL
                ORDER BY match_score DESC, created_at DESC
                LIMIT 5
                """
            ).fetchall()

        return {
            "total": int(row["total"] or 0),
            "passed_prefilter": int(row["passed_prefilter"] or 0),
            "notified": int(row["notified"] or 0),
            "avg_score": round(float(row["avg_score"]), 1) if row["avg_score"] is not None else None,
            "top": [dict(r) for r in top_rows],
        }
