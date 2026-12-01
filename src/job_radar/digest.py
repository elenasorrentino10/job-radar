"""Render the digest as Markdown, plain text (Slack) and HTML (email).

Every posting links back to the board it came from, and the footer names both
sources, as Remotive and We Work Remotely ask.
"""
from __future__ import annotations

from html import escape

from .models import ScoredJob

SOURCES = {
    "remotive": ("Remotive", "https://remotive.com"),
    "weworkremotely": ("We Work Remotely", "https://weworkremotely.com"),
}
ATTRIBUTION = "Jobs via Remotive (remotive.com) and We Work Remotely (weworkremotely.com)."


def _n(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def _summary(stats: dict) -> str:
    return (f"{_n(stats['new'], 'new posting')}, {stats['shown']} in this digest. "
            f"Dropped: {stats['rejected']} by your rules, {stats['below_min_score']} below your minimum score, "
            f"{_n(stats['duplicates'], 'duplicate')}, {stats['already_sent']} already sent.")


def _why(s: ScoredJob) -> str:
    parts = []
    if s.matched:
        parts.append("skills: " + ", ".join(s.matched))
    parts += s.notes
    return "; ".join(parts)


def _where(s: ScoredJob) -> str:
    return " · ".join(x for x in (s.job.company, s.job.location or "location not stated") if x)


def markdown(jobs: list[ScoredJob], profile_name: str, day: str, stats: dict) -> str:
    lines = [f"# Job radar · {day}", "", f"Profile: *{profile_name}*  ",
             _summary(stats), ""]
    if not jobs:
        lines.append("Nothing above your minimum score today.")
    for i, s in enumerate(jobs, 1):
        name, _ = SOURCES.get(s.job.source, (s.job.source, ""))
        lines += [f"{i}. **[{s.job.title}]({s.job.url})** · {s.score}/100  ",
                  f"   {_where(s)} · via {name}  ",
                  f"   {_why(s)}", ""]
    lines.append(f"_{ATTRIBUTION}_")
    return "\n".join(lines)


def text(jobs: list[ScoredJob], profile_name: str, day: str, stats: dict) -> str:
    """Slack-friendly: Slack's <url|label> links, no tables."""
    lines = [f"*Job radar · {day}* — {stats['shown']} of {stats['new']} new postings fit _{profile_name}_"]
    if not jobs:
        lines.append("Nothing above your minimum score today.")
    for s in jobs:
        name, _ = SOURCES.get(s.job.source, (s.job.source, ""))
        lines.append(f"• *{s.score}* <{s.job.url}|{s.job.title}> — {_where(s)} (via {name})")
    lines.append(ATTRIBUTION)
    return "\n".join(lines)


def html(jobs: list[ScoredJob], profile_name: str, day: str, stats: dict) -> str:
    rows = []
    for s in jobs:
        name, home = SOURCES.get(s.job.source, (s.job.source, ""))
        rows.append(
            "<tr>"
            f"<td style='padding:8px;font:600 18px system-ui;color:#1a1a1a'>{s.score}</td>"
            f"<td style='padding:8px'><a href='{escape(s.job.url, quote=True)}' style='font-weight:600'>{escape(s.job.title)}</a><br>"
            f"<span style='color:#555'>{escape(_where(s))} · via <a href='{home}'>{escape(name)}</a></span><br>"
            f"<span style='color:#555;font-size:13px'>{escape(_why(s))}</span></td>"
            "</tr>"
        )
    body = "".join(rows) or "<tr><td style='padding:8px'>Nothing above your minimum score today.</td></tr>"
    return (
        "<div style='font:15px/1.45 system-ui,sans-serif;max-width:680px;color:#1a1a1a'>"
        f"<h2 style='margin:0 0 4px'>Job radar · {escape(day)}</h2>"
        f"<p style='margin:0 0 12px;color:#555'>Profile: {escape(profile_name)}<br>{escape(_summary(stats))}</p>"
        f"<table style='border-collapse:collapse'>{body}</table>"
        f"<p style='color:#777;font-size:12px'>{ATTRIBUTION}</p></div>"
    )
