"""Filter and score jobs against a profile. Plain rules, no LLM: every point can be explained.

Two steps:
1. ``check`` drops postings that break a hard rule (wrong title, excluded phrase,
   location ruled out, too many years asked). It returns the reason.
2. ``score`` gives each remaining posting 0-1 per criterion, then a weighted 0-100.
"""
from __future__ import annotations

import re
from datetime import datetime
from functools import lru_cache

from .models import Job, ScoredJob
from .profile import Profile

_YEARS = re.compile(
    r"(?:at least|minimum(?: of)?|min\.?)?\s*(\d{1,2})\s*(?:\+|plus)?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)",
    re.I,
)
_NUMBER = re.compile(r"(\d{1,3}(?:[.,\s]\d{3})+|\d+(?:[.,]\d+)?)\s*(k)?", re.I)


@lru_cache(maxsize=512)
def _phrase(p: str) -> re.Pattern:
    # Whole words, plural allowed: "api" also matches "APIs".
    return re.compile(r"(?<!\w)" + re.escape(p.strip().lower()) + r"(?:s|es)?(?!\w)")


def has(text: str, phrase: str) -> bool:
    """Whole-word, case-insensitive: "eu" matches "EU only" but not "Seoul"; "api" matches "APIs"."""
    return bool(phrase.strip()) and _phrase(phrase).search(text.lower()) is not None


def first(text: str, phrases: list[str]) -> str | None:
    return next((p for p in phrases if has(text, p)), None)


def years_required(text: str) -> int | None:
    """The largest "N years" a posting asks for, or None. "3-5 years" counts as 3."""
    found = [int(m.group(1)) for m in _YEARS.finditer(text)]
    found = [y for y in found if 0 < y <= 20]
    return max(found) if found else None


def salary_range(text: str) -> tuple[float, float] | None:
    """Yearly range from a free-text salary ("$60k - $80k", "50.000-60.000 EUR"). Hourly/monthly are ignored."""
    if not text or re.search(r"/\s*(h|hr|hour|month|mo)\b|per (hour|month)|hourly|monthly", text, re.I):
        return None
    values = []
    for num, k in _NUMBER.findall(text):
        digits = re.sub(r"[.,\s]", "", num) if re.search(r"[.,\s]\d{3}$", num) else num.replace(",", ".")
        try:
            v = float(digits) * (1000 if k else 1)
        except ValueError:
            continue
        if v >= 1000:
            values.append(v)
    return (min(values), max(values)) if values else None


def check(job: Job, p: Profile) -> str | None:
    """None if the job passes the hard rules, otherwise the reason it was dropped."""
    title = job.title
    everything = " ".join([job.title, job.description, " ".join(job.tags)])
    if p.title_include and not first(title, p.title_include):
        return "title not in profile"
    if hit := first(title, p.title_exclude):
        return f"title excluded: {hit}"
    if hit := first(everything, p.text_exclude):
        return f"text excluded: {hit}"
    if job.location and (hit := first(job.location, p.location_reject)):
        return f"location excluded: {hit}"
    if p.max_years is not None and (years := years_required(everything)) and years > p.max_years:
        return f"asks {years}+ years (max {p.max_years})"
    return None


def score(job: Job, p: Profile, today: datetime) -> ScoredJob:
    everything = " ".join([job.title, job.description, " ".join(job.tags)])
    notes: list[str] = []

    matched = [s for s in p.skills if has(everything, s)]
    skills = min(1.0, sum(p.skills[s] for s in matched) / p.skills_target) if p.skills else 1.0

    if hit := first(job.title, p.title_preferred):
        title = 1.0
        notes.append(f"title fits: {hit}")
    else:
        title = 0.5

    if not job.location:
        location = p.location_unknown
        notes.append("location not stated")
    elif hit := first(job.location, p.location_accept):
        location = 1.0
    else:
        location = 0.0
        notes.append(f"location unclear for you: {job.location}")

    years = years_required(everything)
    seniority = p.seniority_unknown if years is None else 1.0
    if years is not None:
        notes.append(f"asks {years}+ years")

    rng = salary_range(job.salary)
    if not p.min_salary:
        salary = 1.0
    elif rng is None:
        salary = p.salary_unknown
    else:
        salary = 1.0 if rng[1] >= p.min_salary else 0.0
        notes.append(f"salary {job.salary}" + ("" if salary else " (below your minimum)"))

    if job.published_at is None:
        freshness = 0.5
    else:
        age = max(0.0, (today - job.published_at).total_seconds() / 86400)
        freshness = max(0.0, 1 - age / p.max_age_days) if p.max_age_days else 1.0
        if age >= 14:
            notes.append(f"posted {int(age)} days ago")

    breakdown = {"skills": skills, "title": title, "location": location,
                 "seniority": seniority, "salary": salary, "freshness": freshness}
    total_w = sum(p.weights.values())
    total = sum(p.weights[k] * v for k, v in breakdown.items()) / total_w
    return ScoredJob(job=job, score=round(100 * total), breakdown=breakdown, matched=matched, notes=notes)
