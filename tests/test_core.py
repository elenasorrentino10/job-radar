import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from job_radar.dedupe import SeenStore, dedupe_batch, job_key
from job_radar.models import Job
from job_radar.normalize import from_remotive, from_weworkremotely, normalize, parse_date, strip_html
from job_radar.profile import Profile, load_profile
from job_radar.radar import run
from job_radar.scoring import check, has, salary_range, score, years_required
from job_radar.sources import parse_rss

ROOT = Path(__file__).resolve().parents[1]
ITEMS = json.loads((ROOT / "data/fixtures/items.json").read_text(encoding="utf-8"))
TODAY = datetime(2026, 12, 1, tzinfo=timezone.utc)


@pytest.fixture
def profile():
    return load_profile(ROOT / "config/profile.example.toml")


def job(**kw):
    base = dict(source="remotive", source_id="1", title="Automation Engineer", company="Acme",
                location="Europe", url="https://example.com/1", published_at=TODAY, description="")
    return Job(**{**base, **kw})


# --- normalize -------------------------------------------------------------

def test_strip_html_and_entities():
    assert strip_html("<p>Python &amp; SQL</p>\n<ul><li>APIs</li></ul>") == "Python & SQL APIs"


def test_parse_date_iso_rfc822_and_naive():
    assert parse_date("2026-11-30T09:00:00").tzinfo is not None
    assert parse_date("Mon, 30 Nov 2026 10:00:00 +0000") == datetime(2026, 11, 30, 10, tzinfo=timezone.utc)
    assert parse_date("not a date") is None and parse_date(None) is None


def test_remotive_mapping():
    j = from_remotive(ITEMS[0]["raw"])
    assert (j.source, j.company, j.location, j.salary) == ("remotive", "Northwind Logistics", "Europe", "€50k - €60k")
    assert "<" not in j.description


def test_wwr_title_split_and_colon_in_title():
    j = from_weworkremotely({"title": "Contoso: Engineer: Platform", "link": "https://example.com/x"})
    assert (j.company, j.title) == ("Contoso", "Engineer: Platform")
    assert from_weworkremotely({"title": "No company here", "link": "u"}).company == ""


def test_normalize_skips_bad_items():
    jobs, errors = normalize([{"source": "monster", "raw": {}}, {"source": "remotive", "raw": {"title": "x"}}])
    assert jobs == [] and len(errors) == 2


def test_parse_rss_matches_n8n_keys():
    xml = b"""<rss><channel><item><title>Acme: Dev</title><link>https://example.com/a</link>
    <guid>g1</guid><pubDate>Mon, 30 Nov 2026 10:00:00 +0000</pubDate><region>Europe Only</region>
    <description>&lt;p&gt;Python&lt;/p&gt;</description></item></channel></rss>"""
    [item] = parse_rss(xml)
    j = from_weworkremotely(item)
    assert (j.company, j.title, j.location, j.description) == ("Acme", "Dev", "Europe Only", "Python")


# --- scoring helpers -------------------------------------------------------

@pytest.mark.parametrize("text,phrase,expected", [
    ("EU only", "eu", True), ("Seoul office", "eu", False), ("REST APIs", "api", True),
    ("rapid growth", "api", False), ("n8n workflows", "n8n", True), ("US only", "us only", True),
])
def test_has_whole_words(text, phrase, expected):
    assert has(text, phrase) is expected


@pytest.mark.parametrize("text,expected", [
    ("5+ years of experience", 5), ("at least 7 years", 7), ("3-5 years", 3),
    ("2 yrs Python and 6+ years overall", 6), ("no number here", None), ("founded 150 years ago", None),
])
def test_years_required(text, expected):
    assert years_required(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("$60k - $80k", (60000, 80000)), ("50.000-60.000 EUR", (50000, 60000)),
    ("$120,000", (120000, 120000)), ("€40/hour", None), ("competitive", None), ("", None),
])
def test_salary_range(text, expected):
    assert salary_range(text) == expected


# --- hard rules -------------------------------------------------------------

@pytest.mark.parametrize("kw,reason", [
    (dict(title="Marketing Manager"), "title not in profile"),
    (dict(title="Staff Automation Engineer"), "title excluded: staff"),
    (dict(description="Commission only role"), "text excluded: commission only"),
    (dict(location="USA Only"), "location excluded: usa only"),
    (dict(description="at least 7 years with Python"), "asks 7+ years (max 5)"),
])
def test_check_drops_with_reason(profile, kw, reason):
    assert check(job(**kw), profile) == reason


def test_check_passes_good_job(profile):
    assert check(job(description="3 years of Python"), profile) is None


# --- score ------------------------------------------------------------------

def test_score_is_0_to_100_and_explained(profile):
    s = score(job(description="Python, SQL, n8n and workflow automation for customer-facing APIs. 2 years.",
                  salary="€50k - €60k"), profile, TODAY)
    assert s.score == 100
    assert {"python", "sql", "n8n", "workflow automation", "api", "customer-facing"} <= set(s.matched)
    assert "title fits: automation engineer" in s.notes


def test_more_skills_never_lower_score(profile):
    low = score(job(description="Python"), profile, TODAY).score
    high = score(job(description="Python, SQL, ETL"), profile, TODAY).score
    assert high > low


def test_freshness_decays_to_zero(profile):
    from datetime import timedelta
    new = score(job(), profile, TODAY).breakdown["freshness"]
    old = score(job(published_at=TODAY - timedelta(days=45)), profile, TODAY).breakdown["freshness"]
    assert new == 1.0 and old == 0.0


def test_unknowns_use_profile_defaults(profile):
    s = score(job(location="", published_at=None), profile, TODAY)
    assert s.breakdown["location"] == profile.location_unknown
    assert s.breakdown["salary"] == profile.salary_unknown
    assert s.breakdown["freshness"] == 0.5


def test_salary_below_minimum(profile):
    s = score(job(salary="$28,000 - $32,000"), profile, TODAY)
    assert s.breakdown["salary"] == 0.0 and any("below your minimum" in n for n in s.notes)


def test_weights_change_ranking():
    a = job(title="Data Engineer", location="", description="Python SQL ETL")
    b = job(title="Developer", location="Europe", description="Python")
    base = {"titles": {"include": ["engineer", "developer"], "preferred": ["data engineer"]},
            "skills": {"weights": {"python": 1, "sql": 1, "etl": 1}, "target": 3},
            "location": {"accept": ["europe"], "unknown": 0}}
    skills_first = Profile.from_dict({**base, "weights": {"skills": 10, "location": 1}})
    location_first = Profile.from_dict({**base, "weights": {"skills": 1, "location": 10}})
    assert score(a, skills_first, TODAY).score > score(b, skills_first, TODAY).score
    assert score(a, location_first, TODAY).score < score(b, location_first, TODAY).score


def test_bad_weights_are_rejected():
    with pytest.raises(ValueError):
        Profile.from_dict({"weights": {"vibes": 3}})
    with pytest.raises(ValueError):
        Profile.from_dict({"weights": {"skills": 0}})


# --- dedupe -----------------------------------------------------------------

def test_cross_posted_job_has_same_key():
    a = job(title="Integration Engineer (Remote)", company="Fabrikam, Inc.")
    b = job(title="integration engineer", company="Fabrikam Inc", source="weworkremotely")
    assert job_key(a) == job_key(b)
    kept, dropped = dedupe_batch([a, b])
    assert kept == [a] and dropped == 1


def test_seen_store_remembers(tmp_path):
    store = SeenStore(tmp_path / "seen.sqlite")
    store.mark([job()], TODAY)
    assert SeenStore(tmp_path / "seen.sqlite").is_seen(job(source="weworkremotely"))


# --- whole pipeline on the fixtures ------------------------------------------

def test_demo_run(profile):
    result = run(ITEMS, profile, SeenStore(), today=TODAY)
    st = result["stats"]
    assert st["received"] == 13 and st["duplicates"] == 1 and st["errors"] == 0
    assert st["shown"] + st["rejected"] + st["below_min_score"] == st["new"]
    titles = [j["title"] for j in result["jobs"]]
    assert titles[0] == "Workflow Automation Engineer"
    for dropped in ("Senior Staff Data Engineer", "Marketing Intern", "Backend Developer", "Sales Automation Developer"):
        assert dropped not in titles
    scores = [j["score"] for j in result["jobs"]]
    assert scores == sorted(scores, reverse=True) and min(scores) >= profile.min_score


def test_second_run_only_shows_new(profile):
    store = SeenStore()
    first = run(ITEMS, profile, store, today=TODAY)
    second = run(ITEMS, profile, store, today=TODAY)
    assert first["count"] > 0 and second["count"] == 0
    assert second["stats"]["already_sent"] == first["count"]


def test_dry_run_remembers_nothing(profile):
    store = SeenStore()
    run(ITEMS, profile, store, today=TODAY, mark_sent=False)
    assert store.count() == 0


def test_digest_links_back_to_sources(profile):
    result = run(ITEMS, profile, SeenStore(), today=TODAY)
    for fmt in ("digest_markdown", "digest_text", "digest_html"):
        assert "Remotive" in result[fmt] and "We Work Remotely" in result[fmt]
        for j in result["jobs"]:
            assert j["url"] in result[fmt]


def test_digest_escapes_html(profile):
    item = {"source": "remotive", "raw": {"id": 1, "url": "https://example.com/x", "title": "<script>Engineer</script>",
                                          "company_name": "A&B", "publication_date": "2026-12-01T00:00:00"}}
    html = run([item], profile, SeenStore(), today=TODAY)["digest_html"]
    assert "<script>" not in html
