# job-radar

**Every morning it reads public remote-job boards, drops what doesn't fit your profile, scores the rest 0–100 and sends you a short digest. You write the profile; every point in the score can be explained.**

![version: v0.1](https://img.shields.io/badge/version-v0.1-blue) [![ci](https://github.com/elenasorrentino10/job-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/elenasorrentino10/job-radar/actions/workflows/ci.yml) ![n8n](https://img.shields.io/badge/n8n-self--hosted-EA4B71) ![Python](https://img.shields.io/badge/Python-3.12-blue) ![data](https://img.shields.io/badge/demo%20data-made%20up-purple)

> **Status: v0.1.** Complete and tested for this version. Limits and next steps are listed below.

![The daily workflow in n8n after a run](docs/img/n8n-daily-radar.png)

> **No personal data inside.** The profile in [`config/profile.example.toml`](config/profile.example.toml) is an example, not a real person. Every company and posting in the demo is made up and links to `example.com`. Your own profile goes in `config/profile.toml`, which git ignores.

## How it works

```mermaid
flowchart LR
  S[n8n: every day 08:00] --> R[Remotive API]
  S --> W[We Work Remotely RSS]
  R --> B[n8n: tag + bundle]
  W --> B
  B --> C[radar-core: normalise, dedupe, filter, score]
  C --> D{anything new?}
  D -->|DIGEST_EMAIL_TO set| E[Email]
  D -->|SLACK_WEBHOOK_URL set| K[Slack]
  C --> P[Latest digest page :8000]
```

1. **n8n fetches** the two public sources once a day and sends one batch to radar-core. It keeps each record in its original shape and only adds where it came from.
2. **radar-core applies the rules** (Python, tested):
   - **normalise** both formats into one schema: Remotive's JSON and the RSS items, where the title is "Company: Role";
   - **drop duplicates**: the same role cross-posted on both boards (company + title, ignoring case, punctuation and tags like "(Remote)"), and postings already sent in an earlier digest (SQLite);
   - **hard rules** from your profile, each with its reason: title words you want or exclude, phrases like "commission only", locations ruled out ("USA only"), more years of experience than you set;
   - **score 0–100** as a weighted mix of six criteria, each 0–1: skills found, title fit, location, seniority, salary, freshness. Unknowns, like a missing location or salary, get the value you choose instead of a silent 0.
3. **You get a digest** with the best postings, why each one scored as it did, and a link back to the original posting. Email and Slack are optional. Without them, the latest digest is at `http://localhost:8000`.

What a digest looks like, built from the made-up postings in [`data/fixtures/`](data/fixtures/) ([full sample](docs/sample-digest.md)):

![Sample digest: six postings ranked by score, each with matched skills and notes](docs/img/sample-digest.png)

## Your profile

Copy the example and edit it. It's plain text, no code:

```toml
[skills]
weights = { python = 3, sql = 2, "workflow automation" = 3, n8n = 3 }
target = 8            # matched weight at which "skills" is full

[location]
accept = ["worldwide", "europe", "emea"]
reject = ["usa only", "north america only"]

[seniority]
max_years = 5         # "7+ years" is dropped

[weights]             # how much each criterion counts
skills = 40
title = 20
location = 15
seniority = 10
salary = 5
freshness = 10
```

Then set `JOB_RADAR_PROFILE=/app/config/profile.toml` in `.env` (Docker) or pass `--profile config/profile.toml` (command line).

## Run it

**With Docker** (n8n + radar-core):

```bash
git clone https://github.com/elenasorrentino10/job-radar && cd job-radar
cp .env.example .env          # optional: email, Slack, your profile
make up                       # docker compose up + imports the workflow
```

Open `http://localhost:5678`, create the local owner account, open **job-radar · daily digest** and run it once. To get the digest by email, set `DIGEST_EMAIL_TO` and choose an SMTP credential in the **Send digest by email** node. For Slack, set `SLACK_WEBHOOK_URL`. When it looks right, publish the workflow so it runs every morning.

**Without n8n** (command line, Python 3.11+):

```bash
pip install -e ".[dev]"
make demo                     # made-up postings, fixed date: prints the digest
python -m job_radar.cli live --profile config/profile.toml --db var/seen.sqlite --out var/digest.html
```

**Without Docker, with n8n** (how I took the screenshot, from Git Bash on Windows):

```bash
JOB_RADAR_DB=var/seen.sqlite uvicorn job_radar.api:create_app --factory --port 8000
# in another terminal (Node 24):
npx n8n@2.48.8 import:workflow --input=workflows/01-daily-radar.json
RADAR_CORE_URL=http://127.0.0.1:8000 N8N_BLOCK_ENV_ACCESS_IN_NODE=false npx n8n@2.48.8 start
```

Use `127.0.0.1`, not `localhost`: Node 24 tries IPv6 first, and uvicorn listens on IPv4 only.

**Tests:** `make test` (50 tests: parsing both formats, whole-word matching, years and salary extraction, every hard rule, weights changing the ranking, duplicates across boards and across days, the API, the digest's links back to the sources). One test also scans the repo for real email addresses and API keys, and another checks that the workflow template ships no credentials.

## Sources and their terms

job-radar only reads what the boards publish openly, for personal use. Please keep it that way:

- **Remotive** ([public API](https://github.com/remotive-com/remote-jobs-api)): link back to the posting's Remotive URL and name Remotive as the source. Fetch a couple of times a day: Remotive advises **at most 4 times a day** and blocks excessive requests. Postings in the public API are delayed by 24 hours. Remotive asks that its jobs are not re-published on other job boards (Jooble, Google Jobs, LinkedIn Jobs and so on).
- **We Work Remotely** ([public RSS feed](https://weworkremotely.com/remote-job-rss-feed)): anyone can use the feed, as long as links are attributed back to We Work Remotely.

The workflow runs once a day, and every digest links each posting to its original page and names both sources. Don't turn the digest into a public job board.

## How it fits with orbit

[orbit](https://github.com/elenasorrentino10/orbit) and job-radar are two halves of the same idea: **n8n for timing and connections, Python for rules that need tests, a human at the end.**

| | orbit | job-radar |
|---|---|---|
| Direction | outgoing: drafts messages *you* might send | incoming: collects postings *others* published |
| Hard part | dates and rhythms (birthdays, "late" contacts) | messy external formats, duplicates, explainable scoring |
| n8n does | weekly schedule, review form, Discord | daily schedule, two source connectors, email/Slack |
| Human step | approve, edit or skip every draft | read a two-minute digest, decide where to apply |

Same layout in both repos: `workflows/` holds the n8n JSON templates, `src/` the tested logic, and `docs/` a guide for people who don't program ([`docs/no-code-guide.md`](docs/no-code-guide.md)).

## Limits

- **Two sources, remote jobs only.** LinkedIn and most company career pages don't offer an open feed, and scraping them breaks their terms.
- **Keyword rules, no LLM.** "Python" in "no Python needed" still counts as a match.
- **Salary is read as written.** No currency conversion, and hourly or monthly figures are ignored.
- **No application tracking.** The digest helps you choose; where you applied stays with you.
- **No import of your own postings.** Only the two sources above, for now.
- **Local use.** radar-core has no login. Don't expose ports 8000 or 5678 to the internet.

## Next

v0.1 stays small on purpose: six criteria that can be read straight from a posting. None of the items below is built yet.

**v0.2: fewer limits, a real interface**

- **Bring your own postings.** Import a CSV or JSON file (title, company, location, link, description, salary) of postings you collected yourself, from any site, and score them with the same rules. From an n8n upload form, from the command line, or from the web page.
- **Salaries you can compare.** Convert every currency to one, with the daily reference rates the European Central Bank publishes for free. Turn hourly and monthly figures into yearly ones, with the hours per year set in your profile.
- **Fewer false matches.** A skill preceded by "no", "not required" or "not needed" stops counting as a match.
- **A small web interface.** One page served by radar-core: sliders for the six weights with the ranking updating live, a table you can sort and filter by source, score and location, the score breakdown for each posting, and a status per posting (to review, applied, interview, offer, skipped) saved only in your own browser. No more editing a text file to tune the profile.
- **Skill gaps.** Which skills come up most often in the postings that score well for you, and are missing from your profile: what to learn next.

**Later**

- **Chance of being picked.** Next to "how much I want this job", a second score for "how well I fit what they ask".
- **Several profiles.** For example "AI engineer" and "data analyst": each posting shows which profile, and so which CV, fits it best.
- **Net pay where you'd live.** You fill a small table per city (tax rate, monthly cost of living) and the radar compares what is left. Real tax rules change too often to compute for every country.
- **Your own criteria, read by an LLM.** Things like time off, flexibility or career growth are rarely stated in a fixed way, so keywords miss them. An LLM would read only the postings that already passed the rules and fill the criteria you define, quoting the sentence it relied on. When a posting doesn't say, it answers "unknown" instead of guessing. The rule-based score stays as it is, and the LLM's view is shown next to it.
- **Company context, with sources.** An optional step could look up public information about the company and show it with links, as context rather than as part of the score.
- **More sources** that offer an open API or feed.

Out of scope on purpose: legal advice on work permits or tax residency for remote work. It depends on each person and changes often.

## License

MIT for the code and the workflow template. n8n itself is under the [Sustainable Use License](https://docs.n8n.io/sustainable-use-license/): fine for personal and internal use. Job postings belong to the boards and companies that publish them.
