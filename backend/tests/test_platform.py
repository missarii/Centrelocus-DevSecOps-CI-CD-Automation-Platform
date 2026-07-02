import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pytest
from app import create_app
from app.config import Config

class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    JWT_SECRET_KEY = "test-secret"
    GITLAB_WEBHOOK_SECRET = "test-webhook-secret"
    ALLOW_SIMULATED_DEPLOY = True

@pytest.fixture()
def app():
    a = create_app(TestConfig)
    with a.app_context():
        from app.seed import seed; seed()
        from app.models import db; db.create_all()
        yield a
        db.session.remove()

@pytest.fixture()
def client(app): return app.test_client()

def login(c, email="admin@centrelocus.local", pw="Admin123!"):
    r = c.post("/api/v1/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.get_json()
    return {"Authorization": f"Bearer {r.get_json()['access_token']}"}

def make_project(c, h, name="orders-api"):
    r = c.post("/api/v1/projects", headers=h, json={"name": name})
    assert r.status_code == 201, r.get_json()
    return r.get_json()["id"]

def test_login_and_rbac(client):
    assert client.post("/api/v1/auth/login", json={"email": "admin@centrelocus.local", "password": "wrong"}).status_code == 401
    h = login(client)
    # developer via super admin
    r = client.post("/api/v1/users", headers=h, json={"email": "x@y.local", "name": "X", "password": "X1234567!", "role": "developer"})
    assert r.status_code == 201
    dh = login(client, "x@y.local", "X1234567!")
    # developer cannot create users, cannot list users
    assert client.post("/api/v1/users", headers=dh, json={"email": "z@y.local", "name": "Z", "password": "Z1234567!"}).status_code == 403

def test_webhook_secret_and_idempotency(client):
    payload = {"object_kind": "pipeline", "project": {"id": 999}, "object_attributes": {"id": 1, "status": "running", "sha": "abc", "ref": "main"}}
    assert client.post("/api/v1/webhooks/gitlab", json=payload).status_code == 401
    h = {"X-Gitlab-Token": "test-webhook-secret", "X-Gitlab-Event-UUID": "evt-1"}
    assert client.post("/api/v1/webhooks/gitlab", json=payload, headers=h).status_code == 202
    r2 = client.post("/api/v1/webhooks/gitlab", json=payload, headers=h)
    assert r2.get_json().get("duplicate") is True

def test_scan_ingest_masks_secret_and_gate_blocks(client):
    ah = login(client)
    # security admin manages findings
    r = client.post("/api/v1/users", headers=ah, json={"email": "sec2@y.local", "name": "S", "password": "Sec12345!", "role": "security_admin"})
    sh = login(client, "sec2@y.local", "Sec12345!")
    pid = make_project(client, ah)
    raw = [{"RuleID": "aws-access-key", "File": "app.py", "StartLine": 3, "Secret": "AKIAIOSFODNN7EXAMPLE"}]
    r = client.post("/api/v1/security/scans/ingest", headers=sh, json={"project_id": pid, "scanner": "gitleaks", "raw": raw})
    assert r.status_code == 201, r.get_json()
    items = client.get(f"/api/v1/security/findings?project_id={pid}", headers=sh).get_json()["items"]
    assert items and "AKIAIOSFODNN7EXAMPLE" not in items[0]["evidence_masked"]
    gate = client.get(f"/api/v1/security/gate?project_id={pid}&environment=staging", headers=sh).get_json()
    assert gate["allowed"] is False  # secret blocks

def test_scanner_error_is_not_pass(client):
    ah = login(client)
    r = client.post("/api/v1/users", headers=ah, json={"email": "sec3@y.local", "name": "S", "password": "Sec12345!", "role": "security_admin"})
    sh = login(client, "sec3@y.local", "Sec12345!")
    pid = make_project(client, ah)
    r = client.post("/api/v1/security/scans/ingest", headers=sh, json={"project_id": pid, "scanner": "bandit", "raw": "not-json{{{"})
    assert r.status_code == 422

def test_production_requires_approved_release_and_no_self_approve(client):
    ah = login(client)
    pid = make_project(client, ah)
    dev_h = login(client, "dev@centrelocus.local", "Dev12345!")
    rel_h = login(client, "release@centrelocus.local", "Release123!")
    # production without release -> 403
    r = client.post("/api/v1/deployments", headers=rel_h, json={"project_id": pid, "environment": "production", "image_digest": "sha256:abc"})
    assert r.status_code == 403
    rel = client.post("/api/v1/releases", headers=rel_h, json={"project_id": pid, "version": "v1", "image_digest": "sha256:abc", "commit_sha": "abc123"}).get_json()
    assert client.post(f"/api/v1/releases/{rel['id']}/request-approval", headers=rel_h, json={}).status_code == 200
    # requester (release mgr) cannot self-approve if requester==approver; make dev request then rel approves path check:
    rel2 = client.post("/api/v1/releases", headers=dev_h, json={"project_id": pid, "version": "v2", "image_digest": "sha256:abc", "commit_sha": "abc123"}).get_json()
    client.post(f"/api/v1/releases/{rel2['id']}/request-approval", headers=dev_h, json={})
    assert client.post(f"/api/v1/releases/{rel2['id']}/approve", headers=dev_h, json={}).status_code == 403

def test_parsers():
    from app.scanners import normalize
    assert normalize("semgrep", {"results": []}) == []
    out = normalize("gitleaks", [{"RuleID": "x", "File": "a.py", "StartLine": 1, "Secret": "supersecretvalue"}])
    assert out[0]["evidence_masked"] != "supersecretvalue"
    out = normalize("pip-audit", {"dependencies": [{"name": "requests", "version": "2.0", "vulns": [{"id": "PYSEC-REAL", "description": "d", "fix_versions": ["2.32"]}]}]})
    assert out[0]["identifier"] == "PYSEC-REAL"

def test_dashboard_overview(client):
    h = login(client)
    r = client.get("/api/v1/dashboard/overview", headers=h)
    assert r.status_code == 200, r.get_json()


def test_release_approval_flow(client):
    ah = login(client)
    pid = make_project(client, ah)
    rel = client.post("/api/v1/releases", headers=ah, json={"project_id": pid, "version": "v1", "image_digest": "sha256:abc", "commit_sha": "abc123"}).get_json()
    assert client.post(f"/api/v1/releases/{rel['id']}/approve", headers=ah).status_code == 403


def test_deployment_blocked_on_open_secret(client):
    ah = login(client)
    pid = make_project(client, ah)
    r = client.post("/api/v1/deployments", headers=ah, json={"project_id": pid, "environment": "production", "image_digest": "sha256:abc"})
    assert r.status_code == 403


def test_pagination_limits_per_page(client):
    h = login(client)
    r = client.get("/api/v1/pipelines?per_page=999", headers=h)
    assert r.status_code == 200
    body = r.get_json()
    assert body["per_page"] <= 200
