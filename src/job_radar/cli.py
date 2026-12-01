"""Command line, for people who don't want n8n.

    python -m job_radar.cli demo                # fixtures, fixed date, prints the digest
    python -m job_radar.cli live --profile config/profile.toml --out digest.html
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .dedupe import SeenStore
from .profile import load_profile
from .radar import run

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "data" / "fixtures" / "items.json"
DEMO_DAY = "2026-12-01"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="job-radar")
    ap.add_argument("mode", choices=["demo", "live"])
    ap.add_argument("--profile", help="TOML profile (default: config/profile.example.toml)")
    ap.add_argument("--db", default=":memory:", help="SQLite file that remembers sent postings")
    ap.add_argument("--out", help="also write the digest here (.md, .html or .json)")
    args = ap.parse_args(argv)

    profile = load_profile(args.profile)
    if args.mode == "demo":
        items = json.loads(FIXTURES.read_text(encoding="utf-8"))
        today = datetime.fromisoformat(DEMO_DAY).replace(tzinfo=timezone.utc)
    else:
        from .sources import fetch_all
        items, today = fetch_all(), None

    result = run(items, profile, SeenStore(args.db), today=today)
    sys.stdout.reconfigure(encoding="utf-8")
    print(result["digest_markdown"])
    if args.out:
        out = Path(args.out)
        key = {".html": "digest_html", ".json": None}.get(out.suffix, "digest_markdown")
        payload = json.dumps(result, indent=2, ensure_ascii=False) if key is None else result[key]
        out.write_text(payload + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
