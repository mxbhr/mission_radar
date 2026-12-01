from __future__ import annotations

import json
import logging
import re
import unicodedata

import requests

from .models import Mission

log = logging.getLogger(__name__)

GITHUB_MODELS_URL = "https://models.github.ai/inference/chat/completions"


def fold(text: str) -> str:
    """Lowercase and strip accents."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def _term_re(term: str) -> re.Pattern:
    escaped = re.escape(fold(term))
    return re.compile(rf"(?<![\w]){escaped}(?![\w])")


class KeywordFilter:
    def __init__(self, include: dict[str, int], exclude: list[str], min_score: int):
        self.include = [(term, weight, _term_re(term)) for term, weight in include.items()]
        self.exclude = [(term, _term_re(term)) for term in exclude]
        self.min_score = min_score

    def apply(self, mission: Mission) -> bool:
        text = fold(mission.text)
        if any(regex.search(text) for _, regex in self.exclude):
            return False
        mission.matched = [term for term, _, regex in self.include if regex.search(text)]
        mission.score = sum(w for term, w, regex in self.include if term in mission.matched)
        return mission.score >= self.min_score


PROMPT = """Tu évalues une annonce de mission freelance pour ce profil :
{profile}

Annonce ({source}) :
Titre : {title}
Extrait : {context}

Réponds uniquement en JSON :
{{"score": <entier 0-10, pertinence pour ce profil>,
  "reason": "<une phrase, pourquoi>",
  "pitch": "<2 phrases d'accroche en français pour répondre au client, formelles, concrètes, sans formule creuse>"}}"""


def ai_score(mission: Mission, profile: str, model: str, token: str) -> bool:
    payload = {
        "model": model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "user",
                "content": PROMPT.format(
                    profile=profile,
                    source=mission.source,
                    title=mission.title,
                    context=mission.context[:500],
                ),
            }
        ],
    }
    try:
        response = requests.post(
            GITHUB_MODELS_URL,
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json=payload,
            timeout=40,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        data = json.loads(content)
        mission.ai_score = max(0, min(10, int(data["score"])))
        mission.ai_reason = str(data.get("reason", "")).strip() or None
        mission.ai_pitch = str(data.get("pitch", "")).strip() or None
        return True
    except (requests.RequestException, KeyError, ValueError, TypeError) as exc:
        log.warning("AI scoring skipped for %s: %s", mission.url, exc)
        return False
