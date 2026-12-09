from __future__ import annotations

import html
from typing import List

import httpx

from job_scout.models import ScreenedVacancy


def format_telegram_message(item: ScreenedVacancy) -> str:
    v = item.vacancy
    ev = item.evaluation
    badge = {
        "strong_match": "🔥 STRONG MATCH",
        "worth_trying": "✅ WORTH TRYING",
        "skip": "⏭ SKIP",
    }.get(ev.verdict, ev.verdict)

    lines: List[str] = [
        f"<b>{badge} ({ev.match_score}/100)</b>",
        f"<b>{html.escape(v.title)}</b> — {html.escape(v.company)}",
    ]

    meta = [p for p in [v.salary_text, v.area, v.schedule] if p]
    if meta:
        lines.append(f"<i>{html.escape(' | '.join(meta))}</i>")

    if ev.reasons_for:
        lines.append("\n<b>Почему подходит:</b>")
        for r in ev.reasons_for:
            lines.append(f"• {html.escape(r)}")

    if ev.risks:
        lines.append("\n<b>Риски:</b>")
        for r in ev.risks:
            lines.append(f"• {html.escape(r)}")

    if ev.cover_letter_draft:
        lines.append("\n<b>Черновик отклика:</b>")
        lines.append(f"<code>{html.escape(ev.cover_letter_draft)}</code>")

    lines.append(f"\n<a href=\"{html.escape(v.url)}\">Открыть вакансию</a>")
    return "\n".join(lines)


class TelegramNotifier:
    """Lightweight async Telegram Bot API notifier."""

    def __init__(self, bot_token: str, chat_id: str, timeout_seconds: float = 15.0) -> None:
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.timeout_seconds = timeout_seconds

    async def send(self, item: ScreenedVacancy) -> None:
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": format_telegram_message(item),
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
