from __future__ import annotations

import html
import logging
import time

import requests

from .models import Mission

log = logging.getLogger(__name__)


def format_mission(mission: Mission) -> str:
    e = html.escape
    score = f"{mission.ai_score}/10" if mission.ai_score is not None else f"{mission.score} pts"
    lines = [f"<b>{e(mission.source)}</b> · {score}", f"<b>{e(mission.title)}</b>"]
    if mission.budget:
        lines.append(f"Budget : {e(mission.budget)}")
    if mission.matched:
        lines.append(f"Mots-clés : {e(', '.join(mission.matched[:6]))}")
    if mission.ai_reason:
        lines.append(f"<i>{e(mission.ai_reason)}</i>")
    if mission.ai_pitch:
        lines.append(f"\nAccroche :\n{e(mission.ai_pitch)}")
    lines.append(f'\n<a href="{e(mission.url, quote=True)}">Voir l\'annonce</a>')
    return "\n".join(lines)[:4000]


class Telegram:
    def __init__(self, token: str, chat_id: str):
        self.url = f"https://api.telegram.org/bot{token}/sendMessage"
        self.chat_id = chat_id

    def send(self, text: str) -> bool:
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        for attempt in range(3):
            try:
                response = requests.post(self.url, json=payload, timeout=20)
            except requests.RequestException as exc:
                log.warning("telegram error: %s", exc)
                time.sleep(2)
                continue
            if response.status_code == 429:
                time.sleep(response.json().get("parameters", {}).get("retry_after", 3))
                continue
            if not response.ok:
                log.error("telegram %s: %s", response.status_code, response.text[:200])
                return False
            return True
        return False


class ConsoleNotifier:
    def send(self, text: str) -> bool:
        print(text, "\n" + "-" * 40)
        return True
