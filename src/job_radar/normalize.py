"""Map each source's own format into one Job schema.

Remotive gives JSON from a REST API; We Work Remotely gives RSS items
(as n8n's RSS Read node or the stdlib parser in ``sources.py`` returns them).
"""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from .models import Job

_TAG = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")
MAX_DESCRIPTION = 4000


def strip_html(text: str | None) -> str:
    """Plain text from an HTML fragment, capped so a huge posting can't flood the digest."""
    if not text:
        return ""
    plain = html.unescape(_TAG.sub(" ", str(text)))
    return _SPACE.sub(" ", plain).strip()[:MAX_DESCRIPTION]


def parse_date(value) -> datetime | None:
    """ISO 8601 (Remotive, n8n isoDate) or RFC 822 (raw RSS pubDate). Always timezone-aware."""
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        s = str(value).strip()
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            try:
                dt = parsedate_to_datetime(s)
            except (TypeError, ValueError):
                return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def from_remotive(raw: dict) -> Job:
    return Job(
        source="remotive",
        source_id=str(raw.get("id", "")) or str(raw.get("url", "")),
        title=(raw.get("title") or "").strip(),
        company=(raw.get("company_name") or "").strip(),
        location=(raw.get("candidate_required_location") or "").strip(),
        url=raw.get("url") or "",
        published_at=parse_date(raw.get("publication_date")),
        salary=(raw.get("salary") or "").strip(),
        description=strip_html(raw.get("description")),
        tags=[str(t) for t in raw.get("tags") or []],
    )


def from_weworkremotely(raw: dict) -> Job:
    # WWR titles look like "Company: Job title".
    head, sep, rest = str(raw.get("title") or "").partition(":")
    title, company = (rest.strip(), head.strip()) if sep else (head.strip(), "")
    return Job(
        source="weworkremotely",
        source_id=str(raw.get("guid") or raw.get("link") or ""),
        title=title,
        company=company,
        location=(raw.get("region") or "").strip(),
        url=raw.get("link") or "",
        published_at=parse_date(raw.get("isoDate") or raw.get("pubDate")),
        description=strip_html(raw.get("content") or raw.get("description") or raw.get("contentSnippet")),
    )


MAPPERS = {"remotive": from_remotive, "weworkremotely": from_weworkremotely}


def normalize(items: list[dict]) -> tuple[list[Job], list[str]]:
    """Items are ``{"source": ..., "raw": {...}}``. Returns jobs and the errors for items that were skipped."""
    jobs: list[Job] = []
    errors: list[str] = []
    for i, item in enumerate(items):
        mapper = MAPPERS.get(item.get("source", ""))
        if mapper is None:
            errors.append(f"item {i}: unknown source {item.get('source')!r}")
            continue
        job = mapper(item.get("raw") or {})
        if not job.title or not job.url:
            errors.append(f"item {i}: missing title or url")
            continue
        jobs.append(job)
    return jobs, errors
