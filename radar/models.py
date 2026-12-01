from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Mission:
    source: str
    url: str
    title: str
    context: str = ""
    budget: str | None = None
    score: int = 0
    matched: list[str] = field(default_factory=list)
    ai_score: int | None = None
    ai_reason: str | None = None
    ai_pitch: str | None = None

    @property
    def key(self) -> str:
        return f"{self.source}|{self.url}"

    @property
    def text(self) -> str:
        return f"{self.title}\n{self.context}"
