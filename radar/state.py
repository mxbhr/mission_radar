from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path


class SeenStore:
    def __init__(self, path: str, retention_days: int):
        self.path = Path(path)
        self.retention = timedelta(days=retention_days)
        self.exists = self.path.exists()
        self.data: dict[str, str] = (
            json.loads(self.path.read_text(encoding="utf-8")) if self.exists else {}
        )

    def __contains__(self, key: str) -> bool:
        return key in self.data

    def add(self, key: str, now: datetime | None = None) -> None:
        now = now or datetime.now(timezone.utc)
        self.data.setdefault(key, now.isoformat(timespec="seconds"))

    def prune(self, now: datetime | None = None) -> None:
        limit = (now or datetime.now(timezone.utc)) - self.retention
        self.data = {
            k: v for k, v in self.data.items() if datetime.fromisoformat(v) >= limit
        }

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(dict(sorted(self.data.items())), indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
