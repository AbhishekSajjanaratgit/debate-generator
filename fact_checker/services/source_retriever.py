"""The only file that talks to Tavily."""

import ipaddress
import logging
from dataclasses import dataclass
from datetime import date
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import httpx
from django.conf import settings

from fact_checker.trusted_domains import TIER_1, TIER_2, quality_tier

logger = logging.getLogger(__name__)

SEARCH_URL = "https://api.tavily.com/search"
SOURCES_PER_CLAIM = 3
EXCERPT_LENGTH = 500
MAX_URL_LENGTH = 1000


class SearchUnavailable(Exception):
    pass


@dataclass
class FoundSource:
    title: str
    url: str
    publisher: str
    published_at: date | None
    snippet: str
    quality_tier: int


def find_sources(claim):
    sources = {}
    for result in _search(claim):
        source = _to_source(result)
        if source:
            sources.setdefault(source.url, source)
    # sorted() keeps Tavily's relevance order within each tier.
    return sorted(sources.values(), key=lambda source: source.quality_tier)[:SOURCES_PER_CLAIM]


def _search(claim):
    if not settings.TAVILY_API_KEY:
        logger.error("TAVILY_API_KEY is not set")
        raise SearchUnavailable
    try:
        response = httpx.post(
            SEARCH_URL,
            headers={"Authorization": f"Bearer {settings.TAVILY_API_KEY}"},
            json={
                "query": claim[:350],
                "search_depth": "basic",
                "max_results": 10,
                "chunks_per_source": 1,
                "include_published_date": True,
                "include_domains": TIER_1 + TIER_2,
                "include_domains_mode": "prefer",
            },
            timeout=20,
        )
        response.raise_for_status()
        return response.json()["results"]
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        logger.warning("Tavily search failed: %s", exc)
        raise SearchUnavailable from exc


def _to_source(result):
    url = result.get("url") or ""
    snippet = (result.get("content") or "").strip()[:EXCERPT_LENGTH]
    host = public_host(url)
    if not host or not snippet:
        return None
    return FoundSource(
        title=(result.get("title") or host)[:500],
        url=url,
        publisher=host.removeprefix("www."),
        published_at=_parse_date(result.get("published_date")),
        snippet=snippet,
        quality_tier=quality_tier(host),
    )


def public_host(url):
    """Return the host of a normal public HTTPS link, or None for anything else."""
    try:
        parts = urlsplit(url)
        host = (parts.hostname or "").rstrip(".")
        port = parts.port
    except ValueError:
        return None
    if parts.scheme != "https" or parts.username or port not in (None, 443):
        return None
    if len(url) > MAX_URL_LENGTH or "." not in host or host.endswith((".local", ".internal")):
        return None
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return host
    return None


def _parse_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        pass
    try:
        return parsedate_to_datetime(value).date()
    except ValueError:
        return None
