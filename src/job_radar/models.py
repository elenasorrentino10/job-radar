"""The one job schema every source is mapped into."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime


@dataclass
class Job:
    source: str  # "remotive" | "weworkremotely"
    source_id: str
    title: str
    company: str
    location: str
    url: str
    published_at: datetime | None
    salary: str = ""
    description: str = ""
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["published_at"] = self.published_at.isoformat() if self.published_at else None
        return d


@dataclass
class ScoredJob:
    job: Job
    score: int  # 0-100
    breakdown: dict[str, float]  # each criterion 0-1, before weights
    matched: list[str]  # skills found in the posting
    notes: list[str]  # short, human-readable reasons

    def to_dict(self) -> dict:
        return {
            **self.job.to_dict(),
            "score": self.score,
            "breakdown": {k: round(v, 2) for k, v in self.breakdown.items()},
            "matched": self.matched,
            "notes": self.notes,
        }


@dataclass
class Rejected:
    job: Job
    reason: str

    def to_dict(self) -> dict:
        return {"title": self.job.title, "company": self.job.company,
                "source": self.job.source, "reason": self.reason}
