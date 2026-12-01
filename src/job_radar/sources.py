"""Read the two public sources without n8n (for the CLI). Standard library only.

Be kind to the sources: Remotive advises fetching at most 4 times a day and blocks
excessive requests; both ask you to link back to them and name them as the source.
"""
from __future__ import annotations

import json
import urllib.request
import xml.etree.ElementTree as ET

REMOTIVE_URL = "https://remotive.com/api/remote-jobs?category=software-dev&limit=100"
WWR_URL = "https://weworkremotely.com/categories/remote-programming-jobs.rss"
USER_AGENT = "job-radar/0.1 (+https://github.com/elenasorrentino10/job-radar)"


def _get(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 - fixed https URLs
        return r.read()


def parse_rss(xml_bytes: bytes) -> list[dict]:
    """RSS <item>s as dicts with the same keys n8n's RSS Read node gives."""
    root = ET.fromstring(xml_bytes)
    items = []
    for it in root.iter("item"):
        get = lambda tag: (it.findtext(tag) or "").strip()  # noqa: E731
        items.append({"title": get("title"), "link": get("link"), "guid": get("guid"),
                      "pubDate": get("pubDate"), "content": get("description"), "region": get("region")})
    return items


def fetch_all() -> list[dict]:
    remotive = json.loads(_get(REMOTIVE_URL)).get("jobs", [])
    wwr = parse_rss(_get(WWR_URL))
    return ([{"source": "remotive", "raw": j} for j in remotive]
            + [{"source": "weworkremotely", "raw": i} for i in wwr])
