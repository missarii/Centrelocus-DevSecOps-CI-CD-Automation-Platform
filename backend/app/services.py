"""Business logic: policy gate, release readiness, deployment + rollback state machine."""
from datetime import datetime, timezone
from .models import db, ScanResult, ScanExecution, SecurityPolicy, PolicyException, Pipeline, ContainerImage, Deployment

DEFAULT_POLICY = {"name": "platform-default",
    "config": {"block_critical": True, "block_high": True, "block_secrets": True,
               "block_unscanned_images": True, "block_on_scanner_error": True,
               "min_coverage": 80.0, "block_failed_tests": True}}

def get_policy():
    p = SecurityPolicy.query.filter_by(enabled=True).order_by(SecurityPolicy.created_at.desc()).first()
    if not p:
        p = SecurityPolicy(name=DEFAULT_POLICY["name"], config=DEFAULT_POLICY["config"], enabled=True)
        db.session.add(p); db.session.commit()
    cfg = dict(DEFAULT_POLICY["config"]); cfg.update(p.config or {})
    return p, cfg

def active_exception_finding_ids(project_id=None):
    now = datetime.now(timezone.utc); ids = set()
    q = PolicyException.query.filter(PolicyException.revoked_at.is_(None), PolicyException.expires_at > now)
    if project_id: q = q.filter((PolicyException.project_id == project_id) | (PolicyException.project_id.is_(None)))
    for e in q.all():
        if e.finding_id: ids.add(e.finding_id)
    return ids

def evaluate_gate(project, pipeline_id=None, commit_sha="", image_digest="", environment="production"):
    """Return (allowed: bool, reasons: list[str], checks: dict). Scanner error != pass."""
    _, cfg = get_policy()
    reasons, checks = [], {}
    exc = active_exception_finding_ids(project.id)
    q = ScanResult.query.filter_by(project_id=project.id, status="open")
    if pipeline_id: q = q.filter_by(pipeline_id=pipeline_id)
    elif commit_sha: q = q.filter_by(commit_sha=commit_sha)
    findings = [f for f in q.all() if f.id not in exc]
    by_sev = {}
    for f in findings: by_sev[f.severity] = by_sev.get(f.severity, 0) + 1
    checks["open_findings_by_severity"] = by_sev
    checks["open_secrets"] = sum(1 for f in findings if f.category == "secret")
    checks["open_critical"] = by_sev.get("critical", 0)
    checks["open_high"] = by_sev.get("high", 0)
    if cfg.get("block_critical") and checks["open_critical"]: reasons.append(f"{checks['open_critical']} critical finding(s) open")
    if cfg.get("block_high") and checks["open_high"]: reasons.append(f"{checks['open_high']} high finding(s) open")
    if cfg.get("block_secrets") and checks["open_secrets"]: reasons.append(f"{checks['open_secrets']} exposed secret(s) detected — revoke/rotate the credential")
    if cfg.get("block_on_scanner_error") and pipeline_id:
        bad = ScanExecution.query.filter_by(pipeline_id=pipeline_id, status="error").count()
        checks["scanner_errors"] = bad
        if bad: reasons.append(f"{bad} scanner execution(s) errored — absence of findings is not a pass")
    if pipeline_id:
        p = Pipeline.query.get(pipeline_id)
        if p:
            checks["pipeline_status"] = p.status; checks["coverage_percent"] = p.coverage_percent
            if cfg.get("block_failed_tests") and p.status not in ("passed", "success"): reasons.append(f"pipeline status is '{p.status}' (must pass)")
            if p.coverage_percent is not None and cfg.get("min_coverage") is not None and p.coverage_percent < float(cfg["min_coverage"]):
                reasons.append(f"coverage {p.coverage_percent}% below threshold {cfg['min_coverage']}%")
    if environment == "production" and cfg.get("block_unscanned_images") and image_digest:
        img = ContainerImage.query.filter_by(project_id=project.id, digest=image_digest).first()
        checks["image_found"] = bool(img); checks["image_scan_status"] = img.scan_status if img else None
        if not img or img.scan_status != "success": reasons.append("image digest not found or not successfully scanned")
        elif img.critical_count: reasons.append(f"image has {img.critical_count} critical vulnerabilities")
    return (len(reasons) == 0, reasons, checks)

def latest_stable_deployment(project_id, environment, exclude_id=None):
    q = Deployment.query.filter_by(project_id=project_id, environment=environment, status="deployed", health_status="healthy")
    if exclude_id: q = q.filter(Deployment.id != exclude_id)
    return q.order_by(Deployment.finished_at.desc().nullslast(), Deployment.created_at.desc()).first()

def start_deployment(project, environment, image_digest, commit_sha, user, release_id=None, approved_by=None, simulated=False):
    prev = latest_stable_deployment(project.id, environment)
    d = Deployment(project_id=project.id, environment=environment, release_id=release_id,
        image_digest=image_digest, commit_sha=commit_sha, status="deploying",
        deployed_by=getattr(user, "id", None), approved_by=approved_by,
        previous_deployment_id=prev.id if prev else None, simulated=simulated,
        started_at=datetime.now(timezone.utc))
    db.session.add(d); db.session.commit()
    if simulated:
        d.status = "deployed"; d.health_status = "healthy"; d.finished_at = datetime.now(timezone.utc)
        db.session.commit()
    return d
