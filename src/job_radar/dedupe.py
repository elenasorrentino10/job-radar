"""Duplicates: the same posting on two boards, twice in one feed, or already sent yesterday."""
from __future__ import annotations

import re
import sqlite3
from datetime import datetime
from pathlib import Path

from .models import Job

_NOISE = re.compile(r"\((?:remote|full[- ]time|contract|m/f/d|f/m/d|m/w/d)[^)]*\)|[^\w\s]", re.I)


def job_key(job: Job) -> str:
    """Company + title, lowercased, without punctuation or tags like "(Remote)".
    The same role on Remotive and We Work Remotely gets the same key."""
    def clean(s: str) -> str:
        return " ".join(_NOISE.sub(" ", s.lower()).split())
    return f"{clean(job.company)}|{clean(job.title)}"


def dedupe_batch(jobs: list[Job]) -> tuple[list[Job], int]:
    """Keep the first copy of each key. Returns the kept jobs and how many were dropped."""
    seen: set[str] = set()
    kept = []
    for job in jobs:
        k = job_key(job)
        if k in seen:
            continue
        seen.add(k)
        kept.append(job)
    return kept, len(jobs) - len(kept)


class SeenStore:
    """Keys already sent in an earlier digest, so tomorrow's digest only has new postings."""

    def __init__(self, path: str | Path = ":memory:"):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, url TEXT, first_seen TEXT)")

    def is_seen(self, job: Job) -> bool:
        return self.db.execute("SELECT 1 FROM seen WHERE key = ?", (job_key(job),)).fetchone() is not None

    def mark(self, jobs: list[Job], when: datetime) -> None:
        self.db.executemany(
            "INSERT OR IGNORE INTO seen (key, url, first_seen) VALUES (?, ?, ?)",
            [(job_key(j), j.url, when.isoformat()) for j in jobs],
        )
        self.db.commit()

    def count(self) -> int:
        return self.db.execute("SELECT COUNT(*) FROM seen").fetchone()[0]
