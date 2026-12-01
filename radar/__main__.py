from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

import yaml

from .notify import ConsoleNotifier, Telegram, format_mission
from .scoring import KeywordFilter, ai_score
from .sources import collect
from .state import SeenStore

log = logging.getLogger("radar")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="radar", description="Freelance mission watcher")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--dry-run", action="store_true", help="print instead of sending, keep state")
    parser.add_argument("--all", action="store_true", help="ignore already seen missions")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))

    if args.dry_run:
        notifier = ConsoleNotifier()
    else:
        token, chat_id = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
        if not token or not chat_id:
            log.error("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set")
            return 1
        notifier = Telegram(token, chat_id)

    state_cfg = config["state"]
    seen = SeenStore(state_cfg["path"], state_cfg["retention_days"])
    missions, errors = collect(config["sources"])
    log.info("%d missions collected", len(missions))

    if not missions and errors:
        log.error("every source failed")
        return 2

    # A source seen for the first time is indexed silently instead of
    # flooding the chat with its whole backlog.
    known_sources = {key.split("|", 1)[0] for key in seen.data}
    new_sources = sorted({m.source for m in missions} - known_sources)
    if new_sources and not args.all:
        indexed = [m for m in missions if m.source in new_sources]
        for m in indexed:
            seen.add(m.key)
        ok = notifier.send(
            f"mission_radar actif sur {', '.join(new_sources)} : "
            f"{len(indexed)} annonces indexées, seules les nouvelles seront signalées."
        )
        if not ok:
            log.error("Telegram message not delivered: check the token, the chat id and /start")
            return 3

    fresh = [m for m in missions if (args.all or m.key not in seen)]

    flt = config["filter"]
    keyword_filter = KeywordFilter(flt["include"], flt["exclude"], flt["min_score"])
    relevant = [m for m in fresh if keyword_filter.apply(m)]
    relevant.sort(key=lambda m: m.score, reverse=True)

    ai_cfg = config.get("ai", {})
    gh_token = os.getenv("GITHUB_TOKEN")
    if ai_cfg.get("enabled") and gh_token:
        for m in relevant[: ai_cfg.get("max_calls_per_run", 10)]:
            if not ai_score(m, ai_cfg["profile"], ai_cfg["model"], gh_token):
                break  # quota or outage: keep keyword scores for the rest
        relevant = [m for m in relevant if m.ai_score is None or m.ai_score >= 5]
        relevant.sort(key=lambda m: (m.ai_score or 0, m.score), reverse=True)

    limit = config.get("notify", {}).get("max_per_run", 15)
    sent = 0
    for m in relevant[:limit]:
        if notifier.send(format_mission(m)):
            sent += 1
    log.info("%d new, %d relevant, %d sent", len(fresh), len(relevant), sent)
    if relevant and sent == 0:
        log.error("Telegram messages not delivered: check the token, the chat id and /start")
        return 3

    for m in fresh:
        seen.add(m.key)
    seen.prune()
    if not args.dry_run:
        seen.save()
    return 0


if __name__ == "__main__":
    sys.exit(main())
