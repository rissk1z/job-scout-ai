from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable, List

from job_scout.models import Vacancy


class DemoVacancySource:
    """Offline realistic dataset for demos, local testing, and CI."""

    async def fetch(self, queries: Iterable[str]) -> List[Vacancy]:
        now = datetime.now(timezone.utc)
        return [
            Vacancy(
                id="demo-1001",
                source="demo",
                title="Junior AI Automation Engineer (Python + LLM)",
                company="FlowCraft Labs",
                url="https://hh.ru/vacancy/demo-1001",
                area="Удалённо",
                experience="noExperience",
                schedule="Удаленная работа",
                salary_text="от 80000 до 120000 RUR",
                snippet_requirement="Python 3.10+, опыт с OpenAI/Claude/DeepSeek API, Telegram-боты, JSON/Pydantic.",
                snippet_responsibility="Автоматизация бизнес-процессов на Python и LLM, интеграции с API и Telegram.",
                description=(
                    "Ищем студента или джуна, который уверенно использует AI-инструменты для разработки "
                    "и умеет собирать надёжные Python-пайплайны: aiogram, httpx, SQLite, Pydantic, "
                    "валидация ответов LLM и базовые автотесты на pytest. Гибкий график, можно совмещать с учёбой."
                ),
                key_skills=["Python", "LLM API", "aiogram", "Pydantic", "pytest"],
                published_at=now,
            ),
            Vacancy(
                id="demo-1002",
                source="demo",
                title="Стажёр Python / Telegram-боты и интеграции",
                company="PulseData Studio",
                url="https://hh.ru/vacancy/demo-1002",
                area="Москва (удалённо)",
                experience="noExperience",
                schedule="Гибкий график",
                salary_text="от 60000 RUR",
                snippet_requirement="Базовый Python, asyncio, работа с внешними REST API и WebSockets.",
                snippet_responsibility="Поддержка и доработка внутренних ботов мониторинга и AI-уведомлений.",
                description=(
                    "Рассмотрим кандидатов 1-2 курса без коммерческого опыта при наличии сильных pet-проектов "
                    "на Python. Приветствуется опыт с asyncio, SQLite/PostgreSQL и LLM-интеграциями."
                ),
                key_skills=["Python", "asyncio", "SQLite", "WebSockets", "Telegram Bot API"],
                published_at=now,
            ),
            Vacancy(
                id="demo-1003",
                source="demo",
                title="Senior Python Backend Developer (Highload)",
                company="EnterpriseBank",
                url="https://hh.ru/vacancy/demo-1003",
                area="Москва",
                experience="between3And6",
                schedule="Полный день",
                salary_text="от 350000 RUR",
                snippet_requirement="Опыт работы от 4 лет, Kafka, Kubernetes, распределённые системы.",
                snippet_responsibility="Проектирование высоконагруженных микросервисов.",
                description="Требуется опыт коммерческой разработки от 4 лет и менторство команды.",
                key_skills=["Python", "Kafka", "Kubernetes"],
                published_at=now,
            ),
            Vacancy(
                id="demo-1004",
                source="demo",
                title="Менеджер по продажам ИТ-решений (без кода)",
                company="SalesForce Pro",
                url="https://hh.ru/vacancy/demo-1004",
                area="Санкт-Петербург",
                experience="noExperience",
                schedule="Полный день",
                salary_text="от 70000 RUR",
                snippet_requirement="Холодные звонки, проведение презентаций, CRM.",
                snippet_responsibility="Поиск клиентов и выполнение плана продаж.",
                description="Работа в офисе 5/2, активные звонки клиентам, программирование не требуется.",
                key_skills=["Продажи", "CRM", "Переговоры"],
                published_at=now,
            ),
        ]
