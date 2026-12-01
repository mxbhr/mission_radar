from __future__ import annotations

import logging
import re
import time
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup, Tag

from .models import Mission

log = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
BUDGET_RE = re.compile(
    r"((?:moins de|plus de)\s*)?\d[\d\s ]*\s?€(?:\s*(?:à|-)\s*\d[\d\s ]*\s?€)?"
    r"|tjm\s*:?\s*\d[\d\s]*\s?(?:€|eur)",
    re.IGNORECASE,
)
CONTEXT_MAX = 600


def normalize_url(url: str) -> str:
    parts = urlsplit(url)
    path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme, parts.netloc.lower(), path, "", ""))


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _card_for(anchor: Tag, max_depth: int = 5) -> Tag:
    """Climb from the link to the element that looks like the listing card."""
    node = anchor
    for _ in range(max_depth):
        parent = node.parent
        if not isinstance(parent, Tag) or parent.name in ("body", "html"):
            break
        # Stop before reaching a container that holds several listings.
        if len(parent.find_all("a", href=True)) > 12:
            break
        node = parent
    return node


def _title_for(anchor: Tag, card: Tag) -> str:
    text = _clean(anchor.get_text(" "))
    if len(text) >= 8:
        return text
    heading = card.find(["h1", "h2", "h3", "h4"])
    if heading:
        return _clean(heading.get_text(" "))
    return text or _clean(anchor.get("title", ""))


def parse_listing(html: str, source: dict) -> list[Mission]:
    soup = BeautifulSoup(html, "html.parser")
    pattern = re.compile(source["link_pattern"])
    base = source["base_url"]
    found: dict[str, Mission] = {}

    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        absolute = urljoin(base + "/", href)
        if urlsplit(absolute).netloc.lower() != urlsplit(base).netloc.lower():
            continue
        if not pattern.match(urlsplit(absolute).path):
            continue

        url = normalize_url(absolute)
        card = _card_for(anchor)
        title = _title_for(anchor, card)
        context = _clean(card.get_text(" "))[:CONTEXT_MAX]
        budget_match = BUDGET_RE.search(context)

        current = found.get(url)
        if current is None or len(title) > len(current.title):
            found[url] = Mission(
                source=source["name"],
                url=url,
                title=title,
                context=context,
                budget=_clean(budget_match.group(0)) if budget_match else None,
            )

    return [m for m in found.values() if m.title]


def fetch(url: str, session: requests.Session, retries: int = 2) -> str:
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            response = session.get(url, timeout=25)
            response.raise_for_status()
            return response.text
        except requests.RequestException as exc:
            last_error = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"{url}: {last_error}")


def collect(sources: list[dict]) -> tuple[list[Mission], list[str]]:
    session = requests.Session()
    session.headers.update(
        {"User-Agent": USER_AGENT, "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.6"}
    )
    missions: dict[str, Mission] = {}
    errors: list[str] = []

    for source in sources:
        count = 0
        for url in source["urls"]:
            try:
                html = fetch(url, session)
            except RuntimeError as exc:
                log.warning("fetch failed: %s", exc)
                errors.append(f"{source['name']}: {exc}")
                continue
            for mission in parse_listing(html, source):
                missions.setdefault(mission.key, mission)
                count += 1
            time.sleep(1)
        if count == 0:
            log.warning("%s: no mission found, the page layout may have changed", source["name"])
        else:
            log.info("%s: %d missions", source["name"], count)

    return list(missions.values()), errors
