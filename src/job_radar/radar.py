"""The whole pipeline in one function: normalize -> dedupe -> filter -> score -> digest."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from . import digest
from .dedupe import SeenStore, dedupe_batch
from .models import Rejected
from .normalize import normalize
from .profile import Profile
from .scoring import check, score


def run(items: list[dict], profile: Profile, store: SeenStore, today: datetime | None = None,
        mark_sent: bool = True) -> dict:
    """``items`` are ``{"source": "remotive" | "weworkremotely", "raw": {...}}``.

    Postings that make it into the digest are remembered in ``store`` (unless ``mark_sent`` is
    False), so the next run only shows new ones. Postings below the minimum score are not
    remembered: if you change your profile they get a second chance.
    """
    today = today or datetime.now(timezone.utc)
    jobs, errors = normalize(items)
    jobs, duplicates = dedupe_batch(jobs)

    fresh = [j for j in jobs if not store.is_seen(j)]
    already_sent = len(jobs) - len(fresh)

    rejected: list[Rejected] = []
    scored = []
    for job in fresh:
        reason = check(job, profile)
        if reason:
            rejected.append(Rejected(job, reason))
        else:
            scored.append(score(job, profile, today))

    scored.sort(key=lambda s: (-s.score, s.job.title))
    shown = [s for s in scored if s.score >= profile.min_score][: profile.max_items]
    if mark_sent:
        store.mark([s.job for s in shown], today)

    day = today.date().isoformat()
    stats = {"received": len(items), "new": len(fresh), "shown": len(shown), "rejected": len(rejected),
             "below_min_score": len([s for s in scored if s.score < profile.min_score]),
             "duplicates": duplicates, "already_sent": already_sent, "errors": len(errors)}
    return {
        "day": day,
        "profile": profile.name,
        "count": len(shown),
        "stats": stats,
        "by_source": dict(Counter(j.source for j in fresh)),
        "reject_reasons": dict(Counter(r.reason.split(":")[0] for r in rejected)),
        "jobs": [s.to_dict() for s in shown],
        "errors": errors[:20],
        "digest_markdown": digest.markdown(shown, profile.name, day, stats),
        "digest_text": digest.text(shown, profile.name, day, stats),
        "digest_html": digest.html(shown, profile.name, day, stats),
    }
