import hashlib, hmac, json
from datetime import datetime, timezone, timedelta
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, create_access_token, create_refresh_token
from werkzeug.security import generate_password_hash, check_password_hash
from .models import (db, User, Project, ProjectMember, Repository, RepositoryEvent, PipelineTemplate,
    Pipeline, PipelineJob, ScanExecution, ScanResult, ContainerImage, DeploymentEnvironment, Release,
    ReleaseApproval, Deployment, InfrastructurePlan, SecurityPolicy, PolicyException, AuditLog, Notification, Integration, now)
from .rbac import has_permission, ROLES
from .audit import audit, notify
from .scanners import normalize
from .services import evaluate_gate, start_deployment, latest_stable_deployment, get_policy, DEFAULT_POLICY
from .gitlab import GitLabClient, GitLabError

api = Blueprint("api", __name__, url_prefix="/api/v1")

def err(msg, code=400, extra=None):
    b = {"error": msg};  b.update(extra or {}); return jsonify(b), code
def ok(data, code=200): return jsonify(data), code
def body(): return request.get_json(silent=True) or {}
def paginate(q):
    try: page = max(1, int(request.args.get("page", 1))); per = min(200, max(1, int(request.args.get("per_page", 50))))
    except ValueError: page, per = 1, 50
    total = q.count()
    return {"items": q.offset((page-1)*per).limit(per).all(), "total": total, "page": page, "per_page": per}
def me(): return User.query.get(get_jwt_identity())
def need(perm):
    u = me()
    if not u or not u.is_active: return None, err("Unauthorized", 401)
    if not has_permission(u.role, perm): return None, err("Forbidden: missing permission " + perm, 403)
    return u, None
def uid(): 
    u = me(); return u.id if u else None

def ser(obj):
    if hasattr(obj, "to_dict"): return obj.to_dict()
    d = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    for k, v in list(d.items()):
        if hasattr(v, "isoformat"): d[k] = v.isoformat()
    return d

# ---------- auth ----------
@api.post("/auth/login")
def login():
    b = body(); email = (b.get("email") or "").strip().lower(); pw = b.get("password") or ""
    u = User.query.filter_by(email=email).first()
    if not u or not u.is_active or not check_password_hash(u.password_hash, pw): return err("Invalid email or password", 401)
    u.last_login_at = now(); db.session.commit()
    audit(u, "auth.login", "user", u.id)
    return ok({"access_token": create_access_token(u.id), "refresh_token": create_refresh_token(u.id), "user": u.to_dict()})
@api.post("/auth/refresh")
@jwt_required(refresh=True)
def refresh(): return ok({"access_token": create_access_token(get_jwt_identity())})
@api.post("/auth/logout")
@jwt_required()
def logout(): audit(me(), "auth.logout", "user", uid()); return ok({"ok": True})
@api.get("/auth/me")
@jwt_required()
def my_profile():
    u = me(); return ok({**u.to_dict(), "permissions": sorted(ROLES.get(u.role, []))})

# ---------- users / roles ----------
@api.get("/users")
@jwt_required()
def list_users():
    u, e = need("projects.read")
    if e: return e
    if u.role not in ("super_admin", "devops_admin"): return err("Forbidden", 403)
    p = paginate(User.query.order_by(User.created_at.desc()))
    return ok({"items": [x.to_dict() for x in p["items"]], "total": p["total"], "page": p["page"], "per_page": p["per_page"]})
@api.post("/users")
@jwt_required()
def create_user():
    u, e = need("*") if False else (me(), None)
    if not u or u.role != "super_admin": return err("Only Super Admin can create users", 403)
    b = body()
    if not b.get("email") or not b.get("password") or not b.get("name"): return err("email, name and password required")
    if b.get("role", "developer") not in ROLES: return err("Invalid role")
    if User.query.filter_by(email=b["email"].lower()).first(): return err("Email already exists", 409)
    nu = User(email=b["email"].lower(), name=b["name"], password_hash=generate_password_hash(b["password"]), role=b.get("role", "developer"))
    db.session.add(nu); db.session.commit(); audit(u, "user.create", "user", nu.id)
    return ok(nu.to_dict(), 201)
@api.patch("/users/<uid_>")
@jwt_required()
def patch_user(uid_):
    u = me()
    if not u or u.role != "super_admin": return err("Only Super Admin can modify users", 403)
    t = User.query.get(uid_)
    if not t: return err("User not found", 404)
    b = body()
    if "role" in b:
        if b["role"] not in ROLES: return err("Invalid role")
        t.role = b["role"]
    if "is_active" in b: t.is_active = bool(b["is_active"])
    if "name" in b: t.name = b["name"]
    db.session.commit(); audit(u, "user.update", "user", t.id); return ok(t.to_dict())
@api.get("/roles")
@jwt_required()
def roles(): return ok({"roles": ROLES})
@api.get("/permissions")
@jwt_required()
def perms(): return ok({"permissions": sorted({p for v in ROLES.values() for p in v})})

# ---------- projects ----------
@api.get("/projects")
@jwt_required()
def list_projects():
    u, e = need("projects.read")
    if e: return e
    q = Project.query.filter_by(status="active")
    if u.role not in ("super_admin", "management", "auditor"):
        member_ids = [m.project_id for m in ProjectMember.query.filter_by(user_id=u.id).all()]
        if member_ids: q = q.filter(db.or_(Project.id.in_(member_ids), Project.owner_id == u.id))
    p = paginate(q.order_by(Project.created_at.desc()))
    return ok({"items": [ser(x) for x in p["items"]], "total": p["total"], "page": p["page"], "per_page": p["per_page"]})
@api.post("/projects")
@jwt_required()
def create_project():
    u, e = need("projects.create")
    if e: return e
    b = body()
    if not b.get("name"): return err("name required")
    pr = Project(name=b["name"], description=b.get("description",""), language=b.get("language","python"),
        framework=b.get("framework","flask"), owner_id=u.id, default_branch=b.get("default_branch","main"),
        docker_enabled=bool(b.get("docker_enabled", True)), terraform_enabled=bool(b.get("terraform_enabled", False)),
        coverage_threshold=float(b.get("coverage_threshold", 80.0)))
    db.session.add(pr); db.session.flush()
    db.session.add(ProjectMember(project_id=pr.id, user_id=u.id, access="owner"))
    for env, appr in (("development", False), ("testing", False), ("staging", False), ("production", True)):
        db.session.add(DeploymentEnvironment(project_id=pr.id, name=env, requires_approval=appr))
    templ = PipelineTemplate.query.filter_by(is_default=True).first()
    db.session.commit(); audit(u, "project.create", "project", pr.id)
    return ok(ser(pr), 201)
@api.get("/projects/<pid>")
@jwt_required()
def get_project(pid):
    u, e = need("projects.read")
    if e: return e
    pr = Project.query.get(pid)
    if not pr: return err("Project not found", 404)
    return ok({**ser(pr), "environments": [ser(x) for x in DeploymentEnvironment.query.filter_by(project_id=pid).all()],
               "repositories": [x.to_dict() for x in Repository.query.filter_by(project_id=pid).all()]})
@api.patch("/projects/<pid>")
@jwt_required()
def patch_project(pid):
    u, e = need("projects.update")
    if e: return e
    pr = Project.query.get(pid)
    if not pr: return err("Project not found", 404)
    b = body()
    for k in ("name","description","language","framework","default_branch","status"):
        if k in b: setattr(pr, k, b[k])
    if "coverage_threshold" in b: pr.coverage_threshold = float(b["coverage_threshold"])
    if "docker_enabled" in b: pr.docker_enabled = bool(b["docker_enabled"])
    if "terraform_enabled" in b: pr.terraform_enabled = bool(b["terraform_enabled"])
    db.session.commit(); audit(u, "project.update", "project", pr.id); return ok(ser(pr))

# ---------- repositories ----------
@api.post("/repositories/connect")
@jwt_required()
def connect_repo():
    u, e = need("repositories.connect")
    if e: return e
    b = body(); pid = b.get("project_id"); gid = str(b.get("gitlab_project_id") or "")
    if not pid: return err("project_id required")
    if not Project.query.get(pid): return err("Project not found", 404)
    meta = {}
    if gid:
        try: meta = GitLabClient().get_project(gid)
        except GitLabError as ex: return err(f"GitLab lookup failed: {ex}", 502)
    name = b.get("name") or meta.get("name") or "repository"
    url = b.get("url") or meta.get("http_url_to_repo") or ""
    secret = current_app.config.get("GITLAB_WEBHOOK_SECRET", "")
    r = Repository(project_id=pid, gitlab_project_id=gid, name=name, url=url,
        default_branch=b.get("default_branch") or meta.get("default_branch") or "main",
        webhook_secret_masked=("*" * 8) if secret else "")
    db.session.add(r); db.session.commit(); audit(u, "repository.connect", "repository", r.id)
    return ok(r.to_dict(), 201)
@api.delete("/repositories/<rid>")
@jwt_required()
def disconnect_repo(rid):
    u, e = need("repositories.connect")
    if e: return e
    r = Repository.query.get(rid)
    if not r: return err("Repository not found", 404)
    r.disconnected_at = now(); db.session.commit(); audit(u, "repository.disconnect", "repository", r.id)
    return ok({"ok": True, "note": "Token revocation must be done in GitLab; platform disconnected locally."})
@api.get("/repositories/<rid>/branches")
@jwt_required()
def repo_branches(rid):
    u, e = need("repositories.read")
    if e: return e
    r = Repository.query.get(rid)
    if not r or not r.gitlab_project_id: return err("Repository has no GitLab project id", 400)
    try: return ok({"items": GitLabClient().list_branches(r.gitlab_project_id)})
    except GitLabError as ex: return err(str(ex), 502)
@api.get("/repositories/<rid>/commits")
@jwt_required()
def repo_commits(rid):
    u, e = need("repositories.read")
    if e: return e
    r = Repository.query.get(rid)
    if not r or not r.gitlab_project_id: return err("Repository has no GitLab project id", 400)
    try: return ok({"items": GitLabClient().list_commits(r.gitlab_project_id, request.args.get("ref", r.default_branch))})
    except GitLabError as ex: return err(str(ex), 502)
@api.get("/repositories/<rid>/merge-requests")
@jwt_required()
def repo_mrs(rid):
    u, e = need("repositories.read")
    if e: return e
    r = Repository.query.get(rid)
    if not r or not r.gitlab_project_id: return err("Repository has no GitLab project id", 400)
    try: return ok({"items": GitLabClient().list_merge_requests(r.gitlab_project_id)})
    except GitLabError as ex: return err(str(ex), 502)

# ---------- webhooks (idempotent) ----------
@api.post("/webhooks/gitlab")
def gitlab_webhook():
    expected = current_app.config.get("GITLAB_WEBHOOK_SECRET", "")
    if expected:
        got = request.headers.get("X-Gitlab-Token", "")
        if not hmac.compare_digest(got, expected): return err("Invalid webhook token", 401)
    payload = body()
    kind = request.headers.get("X-Gitlab-Event", "") or payload.get("object_kind", "")
    uuid_hdr = request.headers.get("X-Gitlab-Event-UUID", "")
    raw = json.dumps(payload, sort_keys=True).encode()
    base_key = uuid_hdr or hashlib.sha256(raw).hexdigest()
    fp = hashlib.sha256(f"{kind}:{base_key}".encode()).hexdigest()
    if RepositoryEvent.query.filter_by(fingerprint=fp).first():
        return ok({"duplicate": True, "note": "Already processed (idempotent)"})
    gl_pid = str((payload.get("project") or {}).get("id", ""))
    repo = Repository.query.filter_by(gitlab_project_id=gl_pid).first() if gl_pid else None
    ev = RepositoryEvent(repository_id=repo.id if repo else None, event_type=kind or "unknown",
                         fingerprint=fp, gitlab_event_uuid=uuid_hdr, payload=payload)
    db.session.add(ev)
    # Pipeline event -> upsert pipeline record
    if kind == "pipeline" and repo:
        o = payload.get("object_attributes", {})
        _upsert_pipeline(repo, o)
    elif kind == "job" and repo:
        o = payload.get("object_attributes", {})
        _upsert_job(repo, o)
    elif kind == "push" and repo:
        repo.last_event_at = now()
        sha = (payload.get("after") or "")[:40]
        if sha:
            p = Pipeline(project_id=repo.project_id, repository_id=repo.id, ref=payload.get("ref",""),
                         commit_sha=sha, status="created", source="gitlab-webhook")
            db.session.add(p)
    ev.processed = True
    try: db.session.commit()
    except Exception: db.session.rollback(); return ok({"duplicate": True})
    return ok({"ok": True, "event_id": ev.id}, 202)

def _upsert_pipeline(repo, o):
    gid = str(o.get("id", "")); status = o.get("status", "created")
    p = Pipeline.query.filter_by(repository_id=repo.id, gitlab_pipeline_id=gid).first() if gid else None
    if not p:
        p = Pipeline(project_id=repo.project_id, repository_id=repo.id, gitlab_pipeline_id=gid, source="gitlab-webhook")
        db.session.add(p)
    p.status = status; p.commit_sha = o.get("sha", p.commit_sha or ""); p.ref = o.get("ref", p.ref or "")
    p.web_url = o.get("web_url", p.web_url or "")
    if o.get("duration"): p.duration_seconds = float(o["duration"])
    from flask import current_app as ca
    pr = Project.query.get(repo.project_id)
    if pr: pr.last_pipeline_status = status

def _upsert_job(repo, o):
    pid_gid = str(o.get("pipeline_id", ""))
    p = Pipeline.query.filter_by(repository_id=repo.id, gitlab_pipeline_id=pid_gid).first() if pid_gid else None
    if not p: return
    j = PipelineJob.query.filter_by(pipeline_id=p.id, gitlab_job_id=str(o.get("id",""))).first()
    if not j:
        j = PipelineJob(pipeline_id=p.id, gitlab_job_id=str(o.get("id","")), name=o.get("name","job"), stage=o.get("stage",""))
        db.session.add(j)
    j.status = o.get("status", j.status); j.name = o.get("name", j.name); j.stage = o.get("stage", j.stage)

@api.get("/webhooks/events")
@jwt_required()
def list_events():
    u, e = need("pipelines.read")
    if e: return e
    p = paginate(RepositoryEvent.query.order_by(RepositoryEvent.received_at.desc()))
    return ok({"items": [{"id": x.id, "event_type": x.event_type, "processed": x.processed, "received_at": x.received_at.isoformat() if x.received_at else None} for x in p["items"]], "total": p["total"], "page": p["page"], "per_page": p["per_page"]})

# ---------- pipeline templates ----------
@api.get("/pipeline-templates")
@jwt_required()
def list_templates():
    u, e = need("pipelines.read")
    if e: return e
    return ok({"items": [ser(x) for x in PipelineTemplate.query.all()]})
@api.post("/pipeline-templates")
@jwt_required()
def create_template():
    u, e = need("pipelines.trigger")
    if e: return e
    b = body()
    if not b.get("name"): return err("name required")
    t = PipelineTemplate(name=b["name"], description=b.get("description",""), language=b.get("language","python"),
        stages=b.get("stages", []), config_yaml=b.get("config_yaml",""), is_default=bool(b.get("is_default", False)))
    db.session.add(t); db.session.commit(); audit(u, "template.create", "pipeline_template", t.id)
    return ok(ser(t), 201)

# ---------- pipelines ----------
@api.get("/pipelines")
@jwt_required()
def list_pipelines():
    u, e = need("pipelines.read")
    if e: return e
    q = Pipeline.query.order_by(Pipeline.created_at.desc())
    if request.args.get("project_id"): q = q.filter_by(project_id=request.args["project_id"])
    if request.args.get("status"): q = q.filter_by(status=request.args["status"])
    p = paginate(q); return ok({"items": [x.to_dict() for x in p["items"]], "total": p["total"], "page": p["page"], "per_page": p["per_page"]})
@api.post("/pipelines/trigger")
@jwt_required()
def trigger_pipeline():
    u, e = need("pipelines.trigger")
    if e: return e
    b = body(); pid = b.get("project_id"); ref = b.get("ref", "main")
    if not pid: return err("project_id required")
    repo = Repository.query.filter_by(project_id=pid).filter(Repository.disconnected_at.is_(None)).first()
    if not repo: return err("No connected repository for project", 400)
    if not repo.gitlab_project_id: return err("Repository has no GitLab project id", 400)
    try: gl = GitLabClient().trigger_pipeline(repo.gitlab_project_id, ref)
    except GitLabError as ex: return err(str(ex), 502)
    p = Pipeline(project_id=pid, repository_id=repo.id, gitlab_pipeline_id=str(gl.get("id","")), ref=ref,
                 commit_sha=gl.get("sha",""), status=gl.get("status","created"), source="api", triggered_by=u.id, web_url=gl.get("web_url",""))
    db.session.add(p); db.session.commit(); audit(u, "pipeline.trigger", "pipeline", p.id)
    return ok(p.to_dict(), 201)
@api.get("/pipelines/<pid>")
@jwt_required()
def get_pipeline(pid):
    u, e = need("pipelines.read")
    if e: return e
    p = Pipeline.query.get(pid)
    if not p: return err("Pipeline not found", 404)
    jobs = [x.to_dict() for x in PipelineJob.query.filter_by(pipeline_id=pid).all()]
    return ok({**p.to_dict(), "jobs": jobs})
@api.post("/pipelines/<pid>/retry")
@jwt_required()
def retry_pipeline(pid):
    u, e = need("pipelines.retry")
    if e: return e
    p = Pipeline.query.get(pid)
    if not p or not p.gitlab_pipeline_id: return err("Pipeline not found or not from GitLab", 404)
    repo = Repository.query.get(p.repository_id)
    if not repo or not repo.gitlab_project_id: return err("Repository not connected to GitLab", 400)
    try: gl = GitLabClient().retry_pipeline(repo.gitlab_project_id, p.gitlab_pipeline_id)
    except GitLabError as ex: return err(str(ex), 502)
    p.status = gl.get("status", "running"); db.session.commit(); audit(u, "pipeline.retry", "pipeline", p.id); return ok(p.to_dict())
@api.post("/pipelines/<pid>/cancel")
@jwt_required()
def cancel_pipeline(pid):
    u, e = need("pipelines.cancel")
    if e: return e
    p = Pipeline.query.get(pid)
    if not p or not p.gitlab_pipeline_id: return err("Pipeline not found or not from GitLab", 404)
    repo = Repository.query.get(p.repository_id)
    if not repo or not repo.gitlab_project_id: return err("Repository not connected to GitLab", 400)
    try: gl = GitLabClient().cancel_pipeline(repo.gitlab_project_id, p.gitlab_pipeline_id)
    except GitLabError as ex: return err(str(ex), 502)
    p.status = gl.get("status", "canceled"); db.session.commit(); audit(u, "pipeline.cancel", "pipeline", p.id); return ok(p.to_dict())
@api.get("/pipelines/<pid>/jobs")
@jwt_required()
def pipeline_jobs(pid):
    u, e = need("pipelines.read")
    if e: return e
    return ok({"items": [x.to_dict() for x in PipelineJob.query.filter_by(pipeline_id=pid).all()]})
@api.get("/pipelines/<pid>/logs")
@jwt_required()
def pipeline_logs(pid):
    u, e = need("pipelines.read")
    if e: return e
    p = Pipeline.query.get(pid)
    if not p: return err("Pipeline not found", 404)
    return ok({"note": "Job logs are fetched from GitLab; large logs belong in object storage, not PostgreSQL.",
               "web_url": p.web_url, "jobs": [x.to_dict() for x in PipelineJob.query.filter_by(pipeline_id=pid).all()]})

@api.get("/pipelines/<pid>/artifacts")
@jwt_required()
def pipeline_artifacts(pid):
    u, e = need("pipelines.read")
    if e: return e
    p = Pipeline.query.get(pid)
    if not p: return err("Pipeline not found", 404)
    scans = [ser(x) for x in ScanExecution.query.filter_by(pipeline_id=pid).all()]
    images = [ser(x) for x in ContainerImage.query.filter_by(pipeline_id=pid).all()]
    return ok({"scans": scans, "images": images, "note": "Artifact files live in GitLab/S3; platform stores references only."})

# ---------- security ----------
@api.get("/security/findings")
@jwt_required()
def list_findings():
    u, e = need("security.findings.read")
    if e: return e
    q = ScanResult.query.order_by(ScanResult.created_at.desc())
    for k in ("project_id", "scanner", "severity", "category", "status", "commit_sha"):
        if request.args.get(k): q = q.filter_by(**{k: request.args[k]})
    if request.args.get("q"): q = q.filter(ScanResult.title.ilike("%"+request.args["q"]+"%"))
    p = paginate(q); return ok({"items": [x.to_dict() for x in p["items"]], "total": p["total"], "page": p["page"], "per_page": p["per_page"]})
@api.get("/security/findings/<fid>")
@jwt_required()
def get_finding(fid):
    u, e = need("security.findings.read")
    if e: return e
    f = ScanResult.query.get(fid)
    if not f: return err("Finding not found", 404)
    return ok(f.to_dict())
@api.patch("/security/findings/<fid>")
@jwt_required()
def patch_finding(fid):
    u, e = need("security.findings.manage")
    if e: return e
    f = ScanResult.query.get(fid)
    if not f: return err("Finding not found", 404)
    if body().get("status") in ("open", "acknowledged", "resolved", "suppressed"): f.status = body()["status"]
    db.session.commit(); audit(u, "finding.update", "scan_result", f.id); return ok(f.to_dict())
@api.get("/security/scans")
@jwt_required()
def list_scans():
    u, e = need("security.findings.read")
    if e: return e
    q = ScanExecution.query.order_by(ScanExecution.created_at.desc())
    p = paginate(q); return ok({"items": [ser(x) for x in p["items"]], "total": p["total"], "page": p["page"], "per_page": p["per_page"]})
@api.post("/security/scans/ingest")
@jwt_required()
def ingest_scan():
    """Ingest REAL scanner JSON produced by GitLab CI. Body: {project_id, scanner, pipeline_id?, raw: <parsed-json or string>}.
    Marks execution error on parse failure — never a silent pass."""
    u, e = need("security.findings.manage")
    if e: return e
    b = body(); pid = b.get("project_id")
    if not pid or not Project.query.get(pid): return err("Valid project_id required", 400)
    scanner = b.get("scanner", "")
    raw = b.get("raw")
    if raw is None: return err("raw scanner output required (platform never fabricates findings)", 400)
    ex = ScanExecution(project_id=pid, pipeline_id=b.get("pipeline_id"), scanner=scanner, commit_sha=b.get("commit_sha", ""), source=b.get("source", "gitlab-ci"))
    db.session.add(ex); db.session.flush()
    try:
        findings = normalize(scanner, raw)
    except Exception as ex2:
        ex.status = "error"; ex.error = str(ex2)[:1000]; db.session.commit()
        audit(u, "scan.ingest_error", "scan_execution", ex.id, {"scanner": scanner})
        return err(f"Scanner output could not be parsed: {ex2}", 422)
    for f in findings:
        db.session.add(ScanResult(project_id=pid, pipeline_id=b.get("pipeline_id"), scan_execution_id=ex.id,
            commit_sha=b.get("commit_sha", ""), **{k: f.get(k, "") for k in ("scanner","category","title","severity","file_path","line","identifier","description","remediation","evidence_masked")}))
    ex.status = "success"; ex.findings_count = len(findings); ex.executed_at = now()
    if b.get("pipeline_id") and b.get("coverage_percent") is not None:
        pl = Pipeline.query.get(b["pipeline_id"])
        if pl: pl.coverage_percent = float(b["coverage_percent"])
    db.session.commit(); audit(u, "scan.ingest", "scan_execution", ex.id, {"scanner": scanner, "findings": len(findings)})
    if any(f["category"] == "secret" for f in findings):
        notify("Exposed secret detected", "A secret was detected. Revoke/rotate it now; do not just delete the code.", "critical")
    return ok({"execution_id": ex.id, "findings": len(findings)}, 201)
@api.post("/security/scans/execute")
@jwt_required()
def execute_scan_stub():
    u, e = need("security.findings.manage")
    if e: return e
    return err("Scanners execute in GitLab CI jobs (templates provided). Use POST /security/scans/ingest to submit real scanner JSON; this platform does not pretend to run scanners.", 400)
@api.get("/security/reports")
@jwt_required()
def sec_reports():
    u, e = need("security.findings.read")
    if e: return e
    rows = db.session.query(ScanResult.severity, db.func.count()).group_by(ScanResult.severity).all()
    return ok({"by_severity": {k: v for k, v in rows}, "note": "Generated from persisted scan_results only."})
@api.get("/security/gate")
@jwt_required()
def gate_check():
    u, e = need("security.findings.read")
    if e: return e
    pid = request.args.get("project_id")
    if not pid: return err("project_id required")
    pr = Project.query.get(pid)
    if not pr: return err("Project not found", 404)
    # Preview gate over all open findings for project (release creation enforces same logic with pipeline+image)
    allowed, reasons, checks = evaluate_gate(pr, environment=request.args.get("environment", "production"))
    return ok({"allowed": allowed, "reasons": reasons, "checks": checks})
@api.get("/security/policies")
@jwt_required()
def list_policies():
    u, e = need("security.findings.read")
    if e: return e
    p, cfg = get_policy()
    return ok({"policy": ser(p), "config": cfg})
@api.put("/security/policies")
@jwt_required()
def update_policy():
    u, e = need("security.policies.manage")
    if e: return e
    p, _ = get_policy()
    if "config" in body(): p.config = {**DEFAULT_POLICY["config"], **body()["config"]}
    if "enabled" in body(): p.enabled = bool(body()["enabled"])
    p.updated_by = u.id; db.session.commit(); audit(u, "policy.update", "security_policy", p.id)
    return ok(ser(p))
@api.post("/security/exceptions")
@jwt_required()
def create_exception():
    u, e = need("security.policies.manage")
    if e: return e
    b = body()
    if not b.get("justification"): return err("justification required for an exception")
    if not b.get("expires_at"): return err("expires_at required — exceptions must expire")
    try: exp = datetime.fromisoformat(str(b["expires_at"]).replace("Z", "+00:00"))
    except Exception: return err("expires_at must be ISO date/datetime")
    ex = PolicyException(project_id=b.get("project_id"), finding_id=b.get("finding_id"), policy_name=b.get("policy_name",""),
        justification=b["justification"], compensating_controls=b.get("compensating_controls",""), approved_by=u.id, expires_at=exp)
    db.session.add(ex); db.session.commit(); audit(u, "policy.exception_create", "policy_exception", ex.id)
    return ok(ser(ex), 201)
@api.get("/security/exceptions")
@jwt_required()
def list_exceptions():
    u, e = need("security.findings.read")
    if e: return e
    return ok({"items": [ser(x) for x in PolicyException.query.order_by(PolicyException.created_at.desc()).all()]})

# ---------- containers ----------
@api.get("/containers/images")
@jwt_required()
def list_images():
    u, e = need("security.findings.read") if has_permission(me().role, "containers.read") else need("security.findings.read")
    if e: return e
    q = ContainerImage.query.order_by(ContainerImage.created_at.desc())
    if request.args.get("project_id"): q = q.filter_by(project_id=request.args["project_id"])
    p = paginate(q); return ok({"items": [ser(x) for x in p["items"]], "total": p["total"], "page": p["page"], "per_page": p["per_page"]})
@api.post("/containers/images")
@jwt_required()
def register_image():
    u, e = need("pipelines.trigger")
    if e: return e
    b = body()
    if not b.get("project_id") or not b.get("digest"): return err("project_id and immutable digest required")
    img = ContainerImage(project_id=b["project_id"], repository=b.get("repository",""), tag=b.get("tag",""),
        digest=b["digest"], commit_sha=b.get("commit_sha",""), pipeline_id=b.get("pipeline_id"),
        size_bytes=b.get("size_bytes"), scan_status=b.get("scan_status","not-scanned"),
        critical_count=int(b.get("critical_count", 0)), high_count=int(b.get("high_count", 0)))
    db.session.add(img); db.session.commit(); audit(u, "image.register", "container_image", img.id)
    return ok(ser(img), 201)
@api.get("/containers/images/<iid>/scan")
@jwt_required()
def image_scan(iid):
    u, e = need("security.findings.read")
    if e: return e
    img = ContainerImage.query.get(iid)
    if not img: return err("Image not found", 404)
    findings = ScanResult.query.filter_by(project_id=img.project_id, category="container").all()
    return ok({"image": ser(img), "findings": [x.to_dict() for x in findings]})

# ---------- infrastructure ----------
@api.get("/infrastructure/plans")
@jwt_required()
def list_plans():
    u, e = need("security.findings.read")
    if e: return e
    p = paginate(InfrastructurePlan.query.order_by(InfrastructurePlan.created_at.desc()))
    return ok({"items": [ser(x) for x in p["items"]], "total": p["total"], "page": p["page"], "per_page": p["per_page"]})
@api.post("/infrastructure/plans/validate")
@jwt_required()
def validate_plan():
    """Record a Terraform validation result produced by CI (fmt/init/validate/plan + Checkov/Trivy).
    Body includes plan_hash of reviewed artifact. Apply uses that exact hash."""
    u, e = need("infrastructure.plan")
    if e: return e
    b = body()
    if not b.get("project_id"): return err("project_id required")
    plan = InfrastructurePlan(project_id=b["project_id"], environment=b.get("environment","production"),
        status=b.get("status","validated"), plan_hash=b.get("plan_hash",""), terraform_dir=b.get("terraform_dir",""),
        summary=b.get("summary", {}), error=b.get("error",""))
    db.session.add(plan); db.session.commit(); audit(u, "infra.plan_validate", "infrastructure_plan", plan.id)
    return ok(ser(plan), 201)
@api.post("/infrastructure/plans/<pid_>/approve")
@jwt_required()
def approve_plan(pid_):
    u, e = need("infrastructure.approve")
    if e: return e
    plan = InfrastructurePlan.query.get(pid_)
    if not plan: return err("Plan not found", 404)
    if plan.status != "validated": return err("Only validated plans can be approved", 400)
    plan.status = "approved"; plan.approved_by = u.id; db.session.commit()
    audit(u, "infra.plan_approve", "infrastructure_plan", plan.id); return ok(ser(plan))

# ---------- environments / deployments / releases ----------
@api.get("/environments")
@jwt_required()
def list_envs():
    u, e = need("deployments.read")
    if e: return e
    q = DeploymentEnvironment.query
    if request.args.get("project_id"): q = q.filter_by(project_id=request.args["project_id"])
    return ok({"items": [ser(x) for x in q.all()]})
@api.get("/deployments")
@jwt_required()
def list_deployments():
    u, e = need("deployments.read")
    if e: return e
    q = Deployment.query.order_by(Deployment.created_at.desc())
    if request.args.get("project_id"): q = q.filter_by(project_id=request.args["project_id"])
    if request.args.get("environment"): q = q.filter_by(environment=request.args["environment"])
    p = paginate(q); return ok({"items": [x.to_dict() for x in p["items"]], "total": p["total"], "page": p["page"], "per_page": p["per_page"]})
@api.get("/deployments/<did>")
@jwt_required()
def get_deployment(did):
    u, e = need("deployments.read")
    if e: return e
    d = Deployment.query.get(did)
    if not d: return err("Deployment not found", 404)
    return ok(d.to_dict())
@api.post("/deployments")
@jwt_required()
def create_deployment():
    u, e = need("deployments.create")
    if e: return e
    b = body(); pid = b.get("project_id")
    pr = Project.query.get(pid) if pid else None
    if not pr: return err("Valid project_id required", 400)
    env = b.get("environment", "staging")
    digest = b.get("image_digest", ""); sha = b.get("commit_sha", "")
    release_id = b.get("release_id")
    # Production server-side enforcement (never rely on UI hiding)
    rel = Release.query.get(release_id) if release_id else None
    appr = None
    if env == "production":
        if not rel: return err("Production deployment requires an approved release", 403)
        # must be approved by someone other than requester
        appr = ReleaseApproval.query.filter_by(release_id=rel.id, decision="approved").order_by(ReleaseApproval.decided_at.desc()).first()
        if not appr: return err("Release is not approved for production", 403)
        if rel.requested_by and appr.user_id == rel.requested_by: return err("Approver must differ from requester", 403)
        digest = digest or rel.image_digest; sha = sha or rel.commit_sha
    allowed, reasons, checks = evaluate_gate(pr, pipeline_id=(rel.pipeline_id if rel else b.get("pipeline_id")), commit_sha=sha, image_digest=digest, environment=env)
    if not allowed:
        d = Deployment(project_id=pid, environment=env, release_id=release_id, image_digest=digest, commit_sha=sha,
                       status="blocked", deployed_by=u.id, error="; ".join(reasons), approved_by=appr.user_id if appr else None)
        db.session.add(d); db.session.commit(); audit(u, "deployment.blocked", "deployment", d.id, {"reasons": reasons})
        return err("Deployment blocked by policy gate", 403, {"deployment": d.to_dict(), "reasons": reasons, "checks": checks})
    simulated = bool(current_app.config.get("ALLOW_SIMULATED_DEPLOY")) and b.get("simulate") is True
    # Real AWS execution happens in GitLab CI deploy jobs (OIDC). Control plane records intent/history.
    d = start_deployment(pr, env, digest, sha, u, release_id=release_id, approved_by=(appr.user_id if appr else None), simulated=simulated)
    if rel and env == "production": rel.status = "deployed"
    db.session.commit(); audit(u, "deployment.create", "deployment", d.id, {"environment": env, "simulated": simulated})
    return ok({"deployment": d.to_dict(), "note": "Simulated only if ALLOW_SIMULATED_DEPLOY and simulate=true; otherwise status=deploying until CI/AWS webhook confirms health."}, 201)
@api.post("/deployments/<did>/rollback")
@jwt_required()
def rollback(did):
    u, e = need("deployments.rollback")
    if e: return e
    failed = Deployment.query.get(did)
    if not failed: return err("Deployment not found", 404)
    prev = latest_stable_deployment(failed.project_id, failed.environment, exclude_id=failed.id)
    if prev.id == failed.id: prev = None
    if not prev:
        prev2 = Deployment.query.filter_by(project_id=failed.project_id, environment=failed.environment, health_status="healthy").order_by(Deployment.created_at.desc()).all()
        prev = next((x for x in prev2 if x.id != failed.id), None)
    if not prev: return err("No previous stable deployment to roll back to", 400)
    pr = Project.query.get(failed.project_id)
    d = start_deployment(pr, failed.environment, prev.image_digest, prev.commit_sha, u, simulated=failed.simulated)
    d.rollback_of = failed.id; d.status = "deployed"; d.health_status = "healthy"; d.finished_at = now()
    failed.status = "rolled-back"; db.session.commit()
    audit(u, "deployment.rollback", "deployment", d.id, {"rollback_of": failed.id, "restored_digest": prev.image_digest})
    notify("Rollback completed", f"Rolled back to {prev.image_digest[:40]}. DB migrations are NOT auto-reversed.", "warning")
    return ok({"rollback": d.to_dict(), "note": "Uses previous immutable image digest. Database schema changes need separate recovery (expand-and-contract)."})
@api.post("/releases")
@jwt_required()
def create_release():
    u, e = need("releases.request_approval")
    if e: return e
    b = body(); pid = b.get("project_id")
    pr = Project.query.get(pid) if pid else None
    if not pr: return err("Valid project_id required", 400)
    r = Release(project_id=pid, version=b.get("version",""), commit_sha=b.get("commit_sha",""), image_digest=b.get("image_digest",""),
                pipeline_id=b.get("pipeline_id"), environment=b.get("environment","production"), status="draft", created_by=u.id)
    db.session.add(r); db.session.commit(); audit(u, "release.create", "release", r.id)
    return ok(r.to_dict(), 201)
@api.post("/releases/<rid>/request-approval")
@jwt_required()
def request_approval(rid):
    u, e = need("releases.request_approval")
    if e: return e
    r = Release.query.get(rid)
    if not r: return err("Release not found", 404)
    pr = Project.query.get(r.project_id)
    allowed, reasons, checks = evaluate_gate(pr, pipeline_id=r.pipeline_id, commit_sha=r.commit_sha, image_digest=r.image_digest, environment=r.environment)
    r.requested_by = u.id; r.requested_at = now()
    r.status = "ready-for-approval" if allowed else "validation-pending"
    db.session.commit(); audit(u, "release.request_approval", "release", r.id, {"gate": reasons})
    return ok({"release": r.to_dict(), "gate_allowed": allowed, "reasons": reasons, "checks": checks})
@api.post("/releases/<rid>/approve")
@jwt_required()
def approve_release(rid):
    u, e = need("releases.approve")
    if e: return e
    r = Release.query.get(rid)
    if not r: return err("Release not found", 404)
    if r.requested_by and r.requested_by == u.id: return err("Requester cannot approve own release", 403)
    db.session.add(ReleaseApproval(release_id=r.id, user_id=u.id, decision="approved", comment=body().get("comment","")))
    r.status = "approved"; db.session.commit(); audit(u, "release.approve", "release", r.id)
    return ok(r.to_dict())
@api.post("/releases/<rid>/reject")
@jwt_required()
def reject_release(rid):
    u, e = need("releases.approve")
    if e: return e
    r = Release.query.get(rid)
    if not r: return err("Release not found", 404)
    db.session.add(ReleaseApproval(release_id=r.id, user_id=u.id, decision="rejected", comment=body().get("comment","")))
    r.status = "rejected"; db.session.commit(); audit(u, "release.reject", "release", r.id)
    return ok(r.to_dict())
@api.get("/releases")
@jwt_required()
def list_releases():
    u, e = need("releases.read")
    if e: return e
    q = Release.query.order_by(Release.created_at.desc())
    if request.args.get("project_id"): q = q.filter_by(project_id=request.args["project_id"])
    p = paginate(q); return ok({"items": [x.to_dict() for x in p["items"]], "total": p["total"], "page": p["page"], "per_page": p["per_page"]})

# ---------- dashboard / analytics / reports ----------
@api.get("/dashboard/overview")
@jwt_required()
def overview():
    u, e = need("reports.read") if not has_permission(me().role, "pipelines.read") else need("pipelines.read")
    if e: return e
    total = Pipeline.query.count(); passed = Pipeline.query.filter(Pipeline.status.in_(["passed","success"])).count()
    failed = Pipeline.query.filter(Pipeline.status=="failed").count(); running = Pipeline.query.filter(Pipeline.status.in_(["running","pending","created"])).count()
    avgq = db.session.query(db.func.avg(Pipeline.duration_seconds)).scalar()
    avg_cov = db.session.query(db.func.avg(Pipeline.coverage_percent)).scalar()
    crit = ScanResult.query.filter_by(status="open", severity="critical").count()
    blocked = Deployment.query.filter_by(status="blocked").count()
    latest = [x.to_dict() for x in Deployment.query.order_by(Deployment.created_at.desc()).limit(5).all()]
    def grouped(model, col):
        return {str(k): v for k, v in db.session.query(col, db.func.count()).group_by(col).all()}
    by_sev = grouped(ScanResult, ScanResult.severity)
    by_cat = grouped(ScanResult, ScanResult.category)
    open_by_sev = {str(k): v for k, v in db.session.query(ScanResult.severity, db.func.count()).filter_by(status="open").group_by(ScanResult.severity).all()}
    since = now() - timedelta(days=13)
    day_keys = [(since + timedelta(days=i)).date().isoformat() for i in range(14)]
    daily = {d: {"date": d, "total": 0, "passed": 0, "failed": 0, "findings": 0} for d in day_keys}
    for d, s, c in db.session.query(db.func.date(Pipeline.created_at), Pipeline.status, db.func.count()).filter(Pipeline.created_at >= since).group_by(db.func.date(Pipeline.created_at), Pipeline.status).all():
        k = str(d)[:10]
        if k in daily:
            daily[k]["total"] += c
            if s in ("passed", "success"): daily[k]["passed"] += c
            if s == "failed": daily[k]["failed"] += c
    for d, c in db.session.query(db.func.date(ScanResult.created_at), db.func.count()).filter(ScanResult.created_at >= since).group_by(db.func.date(ScanResult.created_at)).all():
        k = str(d)[:10]
        if k in daily: daily[k]["findings"] += c
    # Monthly series Jul-Dec 2026 for the trend chart (demo fixture + any real records in that window)
    m_start = datetime(2026, 7, 1, tzinfo=timezone.utc); m_end = datetime(2027, 1, 1, tzinfo=timezone.utc)
    monthly = {f"2026-{m:02d}": {"month": f"2026-{m:02d}", "label": datetime(2026, m, 1).strftime("%b"), "total": 0, "passed": 0, "failed": 0, "findings": 0} for m in range(7, 13)}
    for d, s, c in db.session.query(db.func.date(Pipeline.created_at), Pipeline.status, db.func.count()).filter(Pipeline.created_at >= m_start, Pipeline.created_at < m_end).group_by(db.func.date(Pipeline.created_at), Pipeline.status).all():
        k = str(d)[:7]
        if k in monthly:
            monthly[k]["total"] += c
            if s in ("passed", "success"): monthly[k]["passed"] += c
            if s == "failed": monthly[k]["failed"] += c
    for d, c in db.session.query(db.func.date(ScanResult.created_at), db.func.count()).filter(ScanResult.created_at >= m_start, ScanResult.created_at < m_end).group_by(db.func.date(ScanResult.created_at)).all():
        k = str(d)[:7]
        if k in monthly: monthly[k]["findings"] += c
    unread = Notification.query.filter(db.or_(Notification.user_id == u.id, Notification.user_id.is_(None)), Notification.is_read == False).count()
    return ok({"pipelines_total": total, "pipelines_passed": passed, "pipelines_failed": failed, "pipelines_running": running,
               "success_rate": round(100*passed/total,1) if total else 0, "avg_duration_seconds": avgq,
               "avg_coverage": round(avg_cov, 1) if avg_cov is not None else None,
               "critical_findings": crit, "blocked_releases": blocked, "latest_deployments": latest,
               "projects_total": Project.query.count(), "repositories_total": Repository.query.count(),
               "users_total": User.query.count(),
               "pipelines_by_status": grouped(Pipeline, Pipeline.status),
               "findings_total": ScanResult.query.count(),
               "open_findings": ScanResult.query.filter_by(status="open").count(),
               "findings_by_severity": by_sev, "open_findings_by_severity": open_by_sev, "findings_by_category": by_cat,
               "scans_total": ScanExecution.query.count(), "scans_by_scanner": grouped(ScanExecution, ScanExecution.scanner),
               "scans_by_status": grouped(ScanExecution, ScanExecution.status),
               "deployments_total": Deployment.query.count(),
               "deployments_by_status": grouped(Deployment, Deployment.status),
               "deployments_by_environment": grouped(Deployment, Deployment.environment),
               "deployments_healthy": Deployment.query.filter_by(health_status="healthy").count(),
               "rollbacks": Deployment.query.filter(Deployment.rollback_of.isnot(None)).count(),
               "releases_total": Release.query.count(), "releases_by_status": grouped(Release, Release.status),
               "images_total": ContainerImage.query.count(),
               "unread_notifications": unread,
               "daily": [daily[d] for d in day_keys],
               "monthly": list(monthly.values()),
               "latest_pipelines": [x.to_dict() for x in Pipeline.query.order_by(Pipeline.created_at.desc()).limit(5).all()],
               "latest_findings": [x.to_dict() for x in ScanResult.query.filter_by(status="open").order_by(ScanResult.created_at.desc()).limit(5).all()]})
@api.get("/dashboard/pipeline-trends")
@jwt_required()
def pipe_trends():
    u, e = need("pipelines.read")
    if e: return e
    rows = db.session.query(db.func.date(Pipeline.created_at), Pipeline.status, db.func.count()).group_by(db.func.date(Pipeline.created_at), Pipeline.status).order_by(db.func.date(Pipeline.created_at)).limit(500).all()
    return ok({"items": [{"date": str(d), "status": s, "count": c} for d,s,c in rows]})
@api.get("/dashboard/security-trends")
@jwt_required()
def sec_trends():
    u, e = need("security.findings.read")
    if e: return e
    rows = db.session.query(ScanResult.severity, db.func.count()).group_by(ScanResult.severity).all()
    return ok({"by_severity": {k:v for k,v in rows}})
@api.get("/reports")
@jwt_required()
def list_reports():
    u, e = need("reports.read")
    if e: return e
    return ok({"reports": ["pipeline-execution","build-success-failure","code-quality","dependency-vulnerability","secret-detection","container-security","infrastructure-security","test-coverage","deployment-history","production-rollback","release-approval","project-security-posture"],
               "note": "Reports are computed live from persisted pipeline/deployment/scan records."})
@api.post("/reports/generate")
@jwt_required()
def gen_report():
    u, e = need("reports.read")
    if e: return e
    kind = body().get("type", "pipeline-execution")
    data = {}
    if kind == "pipeline-execution": data = {"total": Pipeline.query.count(), "by_status": {s: c for s,c in db.session.query(Pipeline.status, db.func.count()).group_by(Pipeline.status).all()}}
    elif kind == "deployment-history": data = {"items": [x.to_dict() for x in Deployment.query.order_by(Deployment.created_at.desc()).limit(200).all()]}
    elif kind == "production-rollback": data = {"items": [x.to_dict() for x in Deployment.query.filter(Deployment.rollback_of.isnot(None)).all()]}
    elif kind == "secret-detection": data = {"items": [x.to_dict() for x in ScanResult.query.filter_by(category="secret").order_by(ScanResult.created_at.desc()).limit(200).all()]}
    elif kind == "dependency-vulnerability": data = {"items": [x.to_dict() for x in ScanResult.query.filter_by(category="dependency").order_by(ScanResult.created_at.desc()).limit(200).all()]}
    elif kind == "container-security": data = {"items": [ser(x) for x in ContainerImage.query.order_by(ContainerImage.created_at.desc()).limit(200).all()]}
    elif kind == "project-security-posture": data = {"by_severity": {k:v for k,v in db.session.query(ScanResult.severity, db.func.count()).group_by(ScanResult.severity).all()}}
    else: data = {"note": "Summary computed", "by_severity": {k:v for k,v in db.session.query(ScanResult.severity, db.func.count()).group_by(ScanResult.severity).all()}, "pipelines": Pipeline.query.count()}
    audit(u, "report.generate", "report", "", {"type": kind})
    return ok({"type": kind, "generated_at": now().isoformat(), "data": data})
@api.get("/audit-logs")
@jwt_required()
def audit_logs():
    u, e = need("audit_logs.read")
    if e: return e
    q = AuditLog.query.order_by(AuditLog.created_at.desc())
    p = paginate(q)
    items = []
    for x in p["items"]:
        d = ser(x); items.append(d)
    return ok({"items": items, "total": p["total"], "page": p["page"], "per_page": p["per_page"]})
@api.get("/notifications")
@jwt_required()
def list_notifications():
    u = me()
    if not u: return err("Unauthorized", 401)
    q = Notification.query.filter(db.or_(Notification.user_id == u.id, Notification.user_id.is_(None))).order_by(Notification.created_at.desc())
    p = paginate(q); return ok({"items": [ser(x) for x in p["items"]], "total": p["total"], "page": p["page"], "per_page": p["per_page"]})
@api.patch("/notifications/<nid>")
@jwt_required()
def read_notification(nid):
    n = Notification.query.get(nid)
    if not n: return err("Not found", 404)
    n.is_read = True; db.session.commit(); return ok(ser(n))
# integrations (masked)
@api.get("/integrations")
@jwt_required()
def list_integrations():
    u = me()
    if not u or u.role not in ("super_admin","devops_admin"): return err("Forbidden", 403)
    out = []
    for x in Integration.query.all():
        d = ser(x); cfg = dict(d.get("config") or {})
        for k in list(cfg):
            if "token" in k.lower() or "secret" in k.lower() or "key" in k.lower(): cfg[k] = "********"
        d["config"] = cfg; out.append(d)
    return ok({"items": out})
@api.post("/integrations")
@jwt_required()
def upsert_integration():
    u = me()
    if not u or u.role != "super_admin": return err("Only Super Admin", 403)
    b = body()
    x = Integration.query.filter_by(kind=b.get("kind","")).first()
    if not x: x = Integration(kind=b.get("kind","")); db.session.add(x)
    x.name = b.get("name", x.name); x.configured = bool(b.get("configured", True)); x.config = b.get("config", {})
    db.session.commit(); audit(u, "integration.update", "integration", x.id); return ok(ser(x))
@api.get("/settings")
@jwt_required()
def settings():
    u = me()
    if not u: return err("Unauthorized", 401)
    _, cfg = get_policy()
    return ok({"policy_config": cfg, "gitlab_configured": bool(current_app.config.get("GITLAB_TOKEN")), "allow_simulated_deploy": bool(current_app.config.get("ALLOW_SIMULATED_DEPLOY")), "aws_region": current_app.config.get("AWS_REGION")})
