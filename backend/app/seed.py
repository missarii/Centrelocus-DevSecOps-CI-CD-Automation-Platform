"""Seed demo users + a clearly-labelled fixture project.

Demo findings are marked source='demo-fixture' and use NO real CVE ids.
Production installs should set SEED_DEMO=0. Scanners in CI produce real findings.
"""
import os, random
from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash
from .models import db, User, Project, ProjectMember, Repository, PipelineTemplate, Pipeline, ScanExecution, ScanResult, ContainerImage, DeploymentEnvironment, Deployment, Release, ReleaseApproval, SecurityPolicy, Notification

STAGES = ["validate","build","quality","security","test","package","container-security","infrastructure","deploy-staging","verify","deploy-production"]
DEFAULT_CONFIG_YAML = """stages: [validate, build, quality, security, test, package, container-security, infrastructure, deploy-staging, verify, deploy-production]
# See templates/ for reusable includes. Pin scanner versions before production use.
"""

def seed():
    if User.query.count() == 0:
        demo = str(os.getenv("SEED_DEMO", "1")).strip().lower() not in ("0", "false", "no", "")
        if demo:
            users = [
                ("admin@centrelocus.local", "Platform Admin", "Admin123!", "super_admin"),
                ("devops@centrelocus.local", "DevOps Engineer", "Devops123!", "devops_admin"),
                ("security@centrelocus.local", "Security Admin", "Security123!", "security_admin"),
                ("dev@centrelocus.local", "Developer", "Dev12345!", "developer"),
                ("release@centrelocus.local", "Release Manager", "Release123!", "release_manager"),
            ]
        else:
            # Clean install: create one admin only. Set a strong password in the
            # environment before the first start, and change it after first login.
            users = [(
                os.getenv("SECUREDEVOPS_BOOTSTRAP_EMAIL", "admin@centrelocus.local").strip().lower(),
                os.getenv("SECUREDEVOPS_BOOTSTRAP_NAME", "Platform Admin"),
                os.getenv("SECUREDEVOPS_BOOTSTRAP_PASSWORD", "Admin123!"),
                "super_admin",
            )]
            print("SEED_DEMO=0: created one bootstrap admin only. Change its password after first login.")
        objs = {}
        for email, name, pw, role in users:
            u = User(email=email, name=name, password_hash=generate_password_hash(pw), role=role)
            db.session.add(u); objs[email] = u
        db.session.flush()
        if not SecurityPolicy.query.filter_by(name="platform-default").first():
            db.session.add(SecurityPolicy(name="platform-default", enabled=True, config={
                "block_critical": True, "block_high": True, "block_secrets": True,
                "block_unscanned_images": True, "block_on_scanner_error": True, "min_coverage": 80.0, "block_failed_tests": True}))
        if not PipelineTemplate.query.filter_by(name="python-flask-standard").first():
            db.session.add(PipelineTemplate(name="python-flask-standard", description="Standard Python/Flask pipeline (11 stages)",
                language="python", stages=STAGES, config_yaml=DEFAULT_CONFIG_YAML, is_default=True))
        if demo:
            admin = objs["admin@centrelocus.local"]
            pr = Project(name="Demo: orders-api (fixture)", description="DEMO FIXTURE project — replace with a real GitLab project. No real scan data.",
                language="python", framework="flask", owner_id=admin.id, default_branch="main", docker_enabled=True, terraform_enabled=True)
            db.session.add(pr); db.session.flush()
            for env, appr in (("development", False), ("testing", False), ("staging", False), ("production", True)):
                db.session.add(DeploymentEnvironment(project_id=pr.id, name=env, requires_approval=appr, ecs_cluster=f"demo-{env}", ecs_service=f"orders-{env}"))
            db.session.add(ProjectMember(project_id=pr.id, user_id=objs["dev@centrelocus.local"].id, access="developer"))
            db.session.add(ProjectMember(project_id=pr.id, user_id=objs["release@centrelocus.local"].id, access="maintainer"))
            db.session.add(Repository(project_id=pr.id, provider="gitlab", gitlab_project_id="", name="orders-api",
                url="https://gitlab.example.invalid/group/orders-api"))
            db.session.add(Pipeline(project_id=pr.id, status="created", source="demo-fixture", ref="main"))
        db.session.commit()
        seed_demo_history()
        return True
    seed_demo_history()
    return False

def seed_demo_history():
    """Add clearly-labelled demo data for Jul-Dec 2026 so charts show history.

    Marked source='demo-fixture'. No fake CVE ids. Dates are set in
    created_at/started_at/finished_at so monthly views are honest.
    Runs once: it skips if a demo-fixture pipeline already has a 2026-07 date.
    """
    demo = str(os.getenv("SEED_DEMO", "1")).strip().lower() not in ("0", "false", "no", "")
    if not demo:
        return False
    pr = Project.query.filter_by(name="Demo: orders-api (fixture)").first()
    if not pr:
        return False
    existing = Pipeline.query.filter(Pipeline.project_id == pr.id, Pipeline.source == "demo-fixture", Pipeline.created_at >= datetime(2026, 7, 1, tzinfo=timezone.utc), Pipeline.created_at < datetime(2026, 8, 1, tzinfo=timezone.utc)).first()
    if existing:
        return False
    rng = random.Random(202607)
    admin = User.query.filter_by(email="admin@centrelocus.local").first()
    dev = User.query.filter_by(email="dev@centrelocus.local").first()
    rel = User.query.filter_by(email="release@centrelocus.local").first()
    repo = Repository.query.filter_by(project_id=pr.id).first()
    scanners = ["semgrep", "bandit", "pip-audit", "gitleaks", "trivy", "ruff"]
    severities = ["critical", "high", "medium", "low"]
    categories = ["sast", "dependency", "secret", "container", "quality"]
    titles = {
        "sast": "Unsafe SQL string format (demo)",
        "dependency": "Outdated package with known fix (demo)",
        "secret": "Hardcoded token in config (demo, value hidden)",
        "container": "Base image has fixes available (demo)",
        "quality": "Unused import and long function (demo)",
    }
    envs = ["development", "testing", "staging", "production"]
    pipelines = []
    for month in range(7, 13):
        for day in range(2, 28, 3):
            n = rng.randint(1, 3)
            for k in range(n):
                start = datetime(2026, month, day, 9 + k * 3, rng.randint(0, 59), tzinfo=timezone.utc)
                r = rng.random()
                if r < 0.72: status = "passed"
                elif r < 0.84: status = "failed"
                elif r < 0.92: status = "running"
                else: status = "canceled"
                duration = float(rng.randint(120, 1800))
                finished = start + timedelta(seconds=duration) if status in ("passed", "failed", "canceled") else None
                sha = f"{rng.getrandbits(160):040x}"
                p = Pipeline(project_id=pr.id, repository_id=repo.id if repo else None, gitlab_pipeline_id=f"demo-2026{month:02d}{day:02d}{k}",
                    ref=rng.choice(["main", "main", "develop"]), commit_sha=sha, status=status, source="demo-fixture",
                    triggered_by=(dev.id if dev else None), duration_seconds=duration,
                    coverage_percent=round(rng.uniform(62, 96), 1) if status == "passed" else round(rng.uniform(40, 80), 1),
                    started_at=start, finished_at=finished, web_url="", created_at=start, updated_at=finished or start)
                db.session.add(p); pipelines.append(p)
    db.session.flush()
    for p in pipelines:
        base = p.started_at or p.created_at
        for sc in rng.sample(scanners, rng.randint(2, 4)):
            ex_at = base + timedelta(minutes=rng.randint(1, 20))
            ex = ScanExecution(project_id=pr.id, pipeline_id=p.id, scanner=sc, status="success", commit_sha=p.commit_sha,
                source="demo-fixture", executed_at=ex_at, created_at=ex_at, updated_at=ex_at)
            db.session.add(ex); db.session.flush()
            count = rng.randint(0, 3)
            ex.findings_count = count
            for i in range(count):
                cat = rng.choice(categories)
                sev = rng.choices(severities, weights=[8, 22, 40, 30])[0]
                status = "open" if rng.random() < 0.45 else rng.choice(["resolved", "acknowledged"])
                at = ex_at + timedelta(minutes=i + 1)
                db.session.add(ScanResult(project_id=pr.id, pipeline_id=p.id, scan_execution_id=ex.id, scanner=sc, category=cat,
                    title=titles[cat], severity=sev, file_path=f"app/module_{i}.py", line=rng.randint(3, 240),
                    commit_sha=p.commit_sha, identifier="demo-rule" if cat == "sast" else "", description="Demo finding from the Jul-Dec 2026 fixture. Not a real vulnerability.",
                    remediation="Fix in code, then re-run the scanner in GitLab CI.", status=status,
                    evidence_masked="********" if cat == "secret" else "", created_at=at, updated_at=at))
        db.session.add(ContainerImage(project_id=pr.id, repository="demo/orders-api", tag="demo", digest=f"sha256:{rng.getrandbits(256):064x}",
            commit_sha=p.commit_sha, pipeline_id=p.id, size_bytes=rng.randint(80_000_000, 420_000_000), scanner="trivy",
            scan_status="scanned", critical_count=rng.randint(0, 2), high_count=rng.randint(0, 5), created_at=base, updated_at=base))
    db.session.flush()
    for month in range(7, 13):
        for j, env in enumerate(envs):
            at = datetime(2026, month, 5 + j * 5, 11, 0, tzinfo=timezone.utc)
            digest = f"sha256:{rng.getrandbits(256):064x}"
            status = "deployed" if rng.random() < 0.82 else "failed"
            health = "healthy" if status == "deployed" else "unhealthy"
            sha = f"{rng.getrandbits(160):040x}"
            rel_obj = None
            if env == "production":
                rel_obj = Release(project_id=pr.id, version=f"v2026.{month}.{j + 1}", commit_sha=sha, image_digest=digest,
                    environment="production", status="deployed" if status == "deployed" else "rolled-back",
                    requested_by=(dev.id if dev else None), requested_at=at - timedelta(days=1), created_by=(dev.id if dev else None),
                    created_at=at - timedelta(days=1), updated_at=at)
                db.session.add(rel_obj); db.session.flush()
                if rel:
                    db.session.add(ReleaseApproval(release_id=rel_obj.id, user_id=rel.id, decision="approved", decided_at=at - timedelta(hours=6), created_at=at - timedelta(hours=6), updated_at=at - timedelta(hours=6)))
            dep = Deployment(project_id=pr.id, environment=env, release_id=rel_obj.id if rel_obj else None, image_digest=digest, commit_sha=sha,
                status=status, health_status=health, deployed_by=(dev.id if dev else None), approved_by=(rel.id if rel and env == "production" else None),
                started_at=at, finished_at=at + timedelta(minutes=18), error="" if status == "deployed" else "Health check failed (demo).",
                simulated=False, created_at=at, updated_at=at + timedelta(minutes=18))
            db.session.add(dep)
            if month >= 9 and env == "production" and rng.random() < 0.25:
                rb_at = at + timedelta(hours=3)
                db.session.add(Deployment(project_id=pr.id, environment=env, release_id=rel_obj.id if rel_obj else None, image_digest=f"sha256:{rng.getrandbits(256):064x}",
                    commit_sha=sha, status="deployed", health_status="healthy", deployed_by=(dev.id if dev else None), approved_by=(rel.id if rel else None),
                    started_at=rb_at, finished_at=rb_at + timedelta(minutes=15), rollback_of=dep.id, created_at=rb_at, updated_at=rb_at + timedelta(minutes=15)))
    db.session.flush()
    if admin:
        db.session.add(Notification(user_id=admin.id, title="Demo data Jul-Dec 2026 loaded", severity="info", is_read=False,
            message="The portal now shows demo history for Jul-Dec 2026. Replace it with real GitLab and AWS records.",
            created_at=datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc), updated_at=datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)))
    db.session.commit()
    return True

if __name__ == "__main__":
    import sys; sys.path.insert(0, ".")
    from app import create_app
    app = create_app()
    with app.app_context():
        created = seed()
        print("Seeded demo users" if created else "Database already seeded")
        print("Demo logins (change immediately): admin@centrelocus.local / Admin123!")
