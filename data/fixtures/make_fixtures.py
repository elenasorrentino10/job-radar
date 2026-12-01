"""Writes items.json: made-up postings in the exact shape of the two sources.

Every company, posting and URL here is invented (example.com). They cover the cases the
rules must handle: good fits, a cross-posted duplicate, too senior, US-only, excluded
phrases, an old posting, a salary below the minimum, a posting with no location.
Run: python data/fixtures/make_fixtures.py
"""
import json
from pathlib import Path

R = lambda i, title, company, loc, date, desc, salary="", tags=(): {  # noqa: E731
    "source": "remotive",
    "raw": {"id": 900000 + i, "url": f"https://example.com/remotive/{i}", "title": title,
            "company_name": company, "category": "Software Development", "tags": list(tags),
            "job_type": "full_time", "publication_date": date, "candidate_required_location": loc,
            "salary": salary, "description": desc}}
W = lambda i, company, title, date, desc, region="": {  # noqa: E731
    "source": "weworkremotely",
    "raw": {"title": f"{company}: {title}", "link": f"https://example.com/wwr/{i}",
            "guid": f"https://example.com/wwr/{i}", "isoDate": date, "region": region,
            "content": desc}}

items = [
    R(1, "Workflow Automation Engineer", "Northwind Logistics", "Europe", "2026-11-30T09:00:00",
      "<p>Build <b>workflow automation</b> with n8n and Python. Connect REST APIs, write SQL, "
      "run small ETL jobs and own customer-facing rollouts. 2+ years of experience.</p>",
      "€50k - €60k", ["python", "api"]),
    R(2, "Integration Engineer (Remote)", "Fabrikam Health", "EMEA", "2026-11-28T12:00:00",
      "<p>Design APIs and data pipelines between hospital systems. Python, Docker, SQL. "
      "Customer-facing role with travel twice a year.</p>", "", ["integration"]),
    W(3, "Contoso Retail", "Solutions Engineer", "2026-11-29T08:00:00Z",
      "<p>Help customers adopt our API. Python scripting, Zapier and n8n workflows, LLM features.</p>",
      "Anywhere in the World"),
    W(4, "Northwind Logistics", "Workflow Automation Engineer", "2026-11-30T10:00:00Z",
      "<p>Same role, cross-posted on another board.</p>", "Europe Only"),
    R(5, "Senior Staff Data Engineer", "Tailspin Analytics", "Worldwide", "2026-11-30T07:00:00",
      "<p>Lead our data platform. 10+ years of experience with Spark.</p>"),
    R(6, "Data Engineer", "Wide World Media", "USA Only", "2026-11-29T15:00:00",
      "<p>ETL and SQL for our ad platform. Python, Airflow.</p>"),
    R(7, "Sales Automation Developer", "Litware Leads", "Worldwide", "2026-11-27T11:00:00",
      "<p>Commission only. Build Zapier automations for our clients.</p>"),
    R(8, "Backend Developer", "Proseware", "Worldwide", "2026-11-26T09:00:00",
      "<p>Go microservices and Kubernetes. Requires at least 7 years of backend experience.</p>"),
    R(9, "Data Engineer", "Adventure Works", "Europe", "2026-10-20T09:00:00",
      "<p>Data pipelines in Python and SQL. ETL on a modern stack.</p>"),
    R(10, "Junior Data Analyst", "Margie's Travel", "Italy", "2026-11-30T16:00:00",
      "<p>Dashboards and SQL reporting. Python is a plus.</p>", "$28,000 - $32,000"),
    W(11, "Blue Harbor Labs", "Frontend Engineer", "2026-11-30T06:00:00Z",
      "<p>React and TypeScript, design systems.</p>"),
    R(12, "AI Integration Engineer", "Trey Research", "", "2026-12-01T06:00:00",
      "<p>Wire LLM features into customer workflows through APIs. Python, n8n, Docker. "
      "3-5 years of experience.</p>"),
    R(13, "Marketing Intern", "Coho Winery", "Europe", "2026-11-30T09:00:00",
      "<p>Social media and newsletters.</p>"),
]

out = Path(__file__).with_name("items.json")
out.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(f"wrote {len(items)} items to {out}")
