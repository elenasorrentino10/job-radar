import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from job_radar.api import create_app

ROOT = Path(__file__).resolve().parents[1]
ITEMS = json.loads((ROOT / "data/fixtures/items.json").read_text(encoding="utf-8"))


def client(tmp_path, monkeypatch):
    monkeypatch.setenv("JOB_RADAR_TODAY", "2026-12-01")
    return TestClient(create_app(db_path=str(tmp_path / "seen.sqlite")))


def test_health(tmp_path, monkeypatch):
    r = client(tmp_path, monkeypatch).get("/health")
    assert r.status_code == 200 and r.json()["ok"] is True


def test_run_then_latest_page(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch)
    assert "No digest yet" in c.get("/").text
    r = c.post("/run", json={"items": ITEMS})
    body = r.json()
    assert r.status_code == 200 and body["count"] > 0 and body["day"] == "2026-12-01"
    assert body["jobs"][0]["title"] in c.get("/").text
    assert c.post("/run", json={"items": ITEMS}).json()["count"] == 0  # already sent


def test_dry_run_via_api(tmp_path, monkeypatch):
    c = client(tmp_path, monkeypatch)
    first = c.post("/run", json={"items": ITEMS, "dry_run": True}).json()["count"]
    assert c.post("/run", json={"items": ITEMS}).json()["count"] == first


def test_empty_batch(tmp_path, monkeypatch):
    body = client(tmp_path, monkeypatch).post("/run", json={"items": []}).json()
    assert body["count"] == 0 and "Nothing above your minimum score" in body["digest_text"]


# --- the workflow template ----------------------------------------------------

def test_workflows_have_no_credentials_or_real_addresses():
    for path in (ROOT / "workflows").glob("*.json"):
        wf = json.loads(path.read_text(encoding="utf-8"))
        for node in wf["nodes"]:
            assert "credentials" not in node, f"{path.name}: {node['name']} ships a credential"
        assert "pinData" not in wf or not wf["pinData"]
        names = {n["name"] for n in wf["nodes"]}
        for src, outs in wf["connections"].items():
            assert src in names
            for branch in outs.get("main", []):
                for link in branch:
                    assert link["node"] in names, f"{path.name}: {src} -> {link['node']}"


# --- privacy guard: nothing personal in the files that ship -------------------

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b")  # not "n8n@2.48.8"
ALLOWED_EMAIL = re.compile(r"@(example\.(com|org)|users\.noreply\.github\.com)$")
SECRETS = re.compile(r"hooks\.slack\.com/services/T|xox[bap]-|sk-[A-Za-z0-9]{20}|AKIA[0-9A-Z]{16}")


def shipped_files():
    try:
        out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        files = [ROOT / f for f in out.split()]
    except (OSError, subprocess.CalledProcessError):
        files = []
    if not files:  # not a git checkout: scan the usual folders
        files = [p for d in ("src", "config", "data", "workflows", "docs") for p in (ROOT / d).rglob("*") if p.is_file()]
    return [f for f in files if f.suffix not in {".png", ".jpg"} and f.exists()]


def test_no_real_emails_or_secrets():
    for f in shipped_files():
        text = f.read_text(encoding="utf-8", errors="ignore")
        for m in EMAIL.finditer(text):
            email = m.group(0)
            assert ALLOWED_EMAIL.search(email), f"{f.name}: {email}"
        assert not SECRETS.search(text), f"{f.name} looks like it contains a secret"
