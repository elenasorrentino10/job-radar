"""Load the profile: what a good job looks like, written by the user in TOML."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[2] / "config" / "profile.example.toml"
CRITERIA = ("skills", "title", "location", "seniority", "salary", "freshness")


@dataclass
class Profile:
    name: str = "unnamed profile"
    title_include: list[str] = field(default_factory=list)
    title_preferred: list[str] = field(default_factory=list)
    title_exclude: list[str] = field(default_factory=list)
    skills: dict[str, float] = field(default_factory=dict)
    skills_target: float = 8
    text_exclude: list[str] = field(default_factory=list)
    location_accept: list[str] = field(default_factory=list)
    location_reject: list[str] = field(default_factory=list)
    location_unknown: float = 0.5
    max_years: int | None = None
    seniority_unknown: float = 0.8
    min_salary: float = 0
    salary_unknown: float = 0.5
    max_age_days: int = 30
    weights: dict[str, float] = field(default_factory=lambda: dict.fromkeys(CRITERIA, 1.0))
    min_score: int = 0
    max_items: int = 15

    @classmethod
    def from_dict(cls, d: dict) -> "Profile":
        low = lambda xs: [str(x).lower() for x in xs or []]  # noqa: E731
        t, s, x = d.get("titles", {}), d.get("skills", {}), d.get("text", {})
        loc, sen, sal = d.get("location", {}), d.get("seniority", {}), d.get("salary", {})
        weights = {k: float(v) for k, v in d.get("weights", {}).items()}
        unknown = set(weights) - set(CRITERIA)
        if unknown:
            raise ValueError(f"unknown criteria in [weights]: {sorted(unknown)}")
        if any(v < 0 for v in weights.values()) or (weights and sum(weights.values()) == 0):
            raise ValueError("[weights] must be >= 0 and not all zero")
        return cls(
            name=d.get("name", "unnamed profile"),
            title_include=low(t.get("include")),
            title_preferred=low(t.get("preferred")),
            title_exclude=low(t.get("exclude")),
            skills={k.lower(): float(v) for k, v in (s.get("weights") or {}).items()},
            skills_target=float(s.get("target", 8)) or 1.0,
            text_exclude=low(x.get("exclude")),
            location_accept=low(loc.get("accept")),
            location_reject=low(loc.get("reject")),
            location_unknown=float(loc.get("unknown", 0.5)),
            max_years=sen.get("max_years"),
            seniority_unknown=float(sen.get("unknown", 0.8)),
            min_salary=float(sal.get("min_yearly", 0)),
            salary_unknown=float(sal.get("unknown", 0.5)),
            max_age_days=int(d.get("freshness", {}).get("max_age_days", 30)),
            weights={**dict.fromkeys(CRITERIA, 0.0), **weights} if weights else dict.fromkeys(CRITERIA, 1.0),
            min_score=int(d.get("digest", {}).get("min_score", 0)),
            max_items=int(d.get("digest", {}).get("max_items", 15)),
        )


def load_profile(path: str | os.PathLike | None = None) -> Profile:
    path = Path(path or os.environ.get("JOB_RADAR_PROFILE") or DEFAULT_PATH)
    with path.open("rb") as f:
        return Profile.from_dict(tomllib.load(f))
