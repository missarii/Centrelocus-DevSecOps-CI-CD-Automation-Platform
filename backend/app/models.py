import uuid
from datetime import datetime, timezone
from sqlalchemy import JSON
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

def new_id(): return str(uuid.uuid4())
def now(): return datetime.now(timezone.utc)

class Base(db.Model):
    __abstract__ = True
    id = db.Column(db.String(36), primary_key=True, default=new_id)
    created_at = db.Column(db.DateTime(timezone=True), default=now, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=now, onupdate=now, nullable=False)

class User(Base):
    __tablename__ = "users"
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    name = db.Column(db.String(255), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(64), nullable=False, default="developer", index=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    last_login_at = db.Column(db.DateTime(timezone=True), nullable=True)
    def to_dict(self):
        return {"id": self.id, "email": self.email, "name": self.name, "role": self.role,
                "is_active": self.is_active, "created_at": self.created_at.isoformat() if self.created_at else None}

class Project(Base):
    __tablename__ = "projects"
    name = db.Column(db.String(255), nullable=False, index=True)
    description = db.Column(db.Text, default="")
    language = db.Column(db.String(64), default="python")
    framework = db.Column(db.String(64), default="flask")
    owner_id = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=True)
    default_branch = db.Column(db.String(255), default="main")
    docker_enabled = db.Column(db.Boolean, default=True)
    terraform_enabled = db.Column(db.Boolean, default=False)
    coverage_threshold = db.Column(db.Float, default=80.0)
    last_pipeline_status = db.Column(db.String(64), default="never")
    status = db.Column(db.String(32), default="active")
    def to_dict(self):
        return {c.name: getattr(self, c.name) for c in self.__table__.columns if c.name not in ("created_at","updated_at")} | {
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "id": self.id}

class ProjectMember(Base):
    __tablename__ = "project_members"
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id"), nullable=False, index=True)
    user_id = db.Column(db.String(36), db.ForeignKey("users.id"), nullable=False, index=True)
    access = db.Column(db.String(32), default="developer")  # viewer|developer|maintainer|owner
    __table_args__ = (db.UniqueConstraint("project_id", "user_id", name="uq_project_member"),)

class Repository(Base):
    __tablename__ = "repositories"
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id"), nullable=False, index=True)
    provider = db.Column(db.String(32), default="gitlab")
    gitlab_project_id = db.Column(db.String(128), index=True)
    name = db.Column(db.String(255), nullable=False)
    url = db.Column(db.String(1024), default="")
    default_branch = db.Column(db.String(255), default="main")
    connected_at = db.Column(db.DateTime(timezone=True), default=now)
    disconnected_at = db.Column(db.DateTime(timezone=True), nullable=True)
    webhook_secret_masked = db.Column(db.String(64), default="")
    last_event_at = db.Column(db.DateTime(timezone=True), nullable=True)
    def to_dict(self):
        d = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        for k in ("connected_at","disconnected_at","last_event_at","created_at","updated_at"):
            v = d.get(k); d[k] = v.isoformat() if hasattr(v, "isoformat") and v else v
        return d

class RepositoryEvent(Base):
    __tablename__ = "repository_events"
    repository_id = db.Column(db.String(36), db.ForeignKey("repositories.id"), nullable=True, index=True)
    event_type = db.Column(db.String(128), index=True)
    fingerprint = db.Column(db.String(64), unique=True, nullable=False, index=True)  # idempotency key
    gitlab_event_uuid = db.Column(db.String(128), default="", index=True)
    payload = db.Column(JSON, default=dict)
    processed = db.Column(db.Boolean, default=False)
    processing_error = db.Column(db.Text, default="")
    received_at = db.Column(db.DateTime(timezone=True), default=now)

class PipelineTemplate(Base):
    __tablename__ = "pipeline_templates"
    name = db.Column(db.String(255), unique=True, nullable=False)
    description = db.Column(db.Text, default="")
    language = db.Column(db.String(64), default="python")
    stages = db.Column(JSON, default=list)
    config_yaml = db.Column(db.Text, default="")
    is_default = db.Column(db.Boolean, default=False)

class Pipeline(Base):
    __tablename__ = "pipelines"
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id"), nullable=False, index=True)
    repository_id = db.Column(db.String(36), db.ForeignKey("repositories.id"), nullable=True, index=True)
    gitlab_pipeline_id = db.Column(db.String(128), index=True)
    ref = db.Column(db.String(512), default="")
    commit_sha = db.Column(db.String(128), default="", index=True)
    status = db.Column(db.String(32), default="created", index=True)
    source = db.Column(db.String(64), default="gitlab-webhook")  # gitlab-webhook|api|demo-fixture
    triggered_by = db.Column(db.String(36), nullable=True)
    duration_seconds = db.Column(db.Float, nullable=True)
    coverage_percent = db.Column(db.Float, nullable=True)
    started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    finished_at = db.Column(db.DateTime(timezone=True), nullable=True)
    web_url = db.Column(db.String(1024), default="")
    def to_dict(self):
        d = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        for k in ("started_at","finished_at","created_at","updated_at"):
            v = d.get(k); d[k] = v.isoformat() if hasattr(v, "isoformat") and v else v
        return d

class PipelineJob(Base):
    __tablename__ = "pipeline_jobs"
    pipeline_id = db.Column(db.String(36), db.ForeignKey("pipelines.id"), nullable=False, index=True)
    gitlab_job_id = db.Column(db.String(128), index=True)
    name = db.Column(db.String(255), nullable=False)
    stage = db.Column(db.String(128), default="")
    status = db.Column(db.String(32), default="created", index=True)
    duration_seconds = db.Column(db.Float, nullable=True)
    web_url = db.Column(db.String(1024), default="")
    def to_dict(self):
        d = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        for k in ("created_at","updated_at"):
            v = d.get(k); d[k] = v.isoformat() if hasattr(v, "isoformat") and v else v
        return d

class ScanExecution(Base):
    __tablename__ = "scan_executions"
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id"), nullable=False, index=True)
    pipeline_id = db.Column(db.String(36), db.ForeignKey("pipelines.id"), nullable=True, index=True)
    scanner = db.Column(db.String(64), nullable=False, index=True)  # semgrep|bandit|pip-audit|gitleaks|trivy|checkov|ruff|mypy
    status = db.Column(db.String(32), default="pending", index=True)  # pending|running|success|failed|error
    commit_sha = db.Column(db.String(128), default="")
    findings_count = db.Column(db.Integer, default=0)
    error = db.Column(db.Text, default="")
    source = db.Column(db.String(64), default="gitlab-ci")  # never claim success if not executed
    executed_at = db.Column(db.DateTime(timezone=True), nullable=True)

# Normalized finding. Raw secret values are NEVER stored (see scanners.mask).
class ScanResult(Base):
    __tablename__ = "scan_results"
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id"), nullable=False, index=True)
    pipeline_id = db.Column(db.String(36), db.ForeignKey("pipelines.id"), nullable=True, index=True)
    scan_execution_id = db.Column(db.String(36), db.ForeignKey("scan_executions.id"), nullable=True, index=True)
    scanner = db.Column(db.String(64), nullable=False, index=True)
    category = db.Column(db.String(64), default="sast", index=True)  # sast|dependency|secret|container|iac|quality
    title = db.Column(db.String(512), default="")
    severity = db.Column(db.String(32), default="medium", index=True)  # critical|high|medium|low|info
    file_path = db.Column(db.String(1024), default="")
    line = db.Column(db.Integer, nullable=True)
    commit_sha = db.Column(db.String(128), default="", index=True)
    identifier = db.Column(db.String(512), default="")  # CVE/rule id ONLY if provided by scanner; never fabricated
    description = db.Column(db.Text, default="")
    remediation = db.Column(db.Text, default="")
    status = db.Column(db.String(32), default="open", index=True)  # open|acknowledged|resolved|suppressed
    evidence_masked = db.Column(db.String(512), default="")
    def to_dict(self):
        d = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        for k in ("created_at","updated_at"):
            v = d.get(k); d[k] = v.isoformat() if hasattr(v, "isoformat") and v else v
        return d

class ContainerImage(Base):
    __tablename__ = "container_images"
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id"), nullable=False, index=True)
    repository = db.Column(db.String(1024), default="")
    tag = db.Column(db.String(255), default="")
    digest = db.Column(db.String(255), default="", index=True)  # immutable identifier; deploys use digest
    commit_sha = db.Column(db.String(128), default="", index=True)
    pipeline_id = db.Column(db.String(36), db.ForeignKey("pipelines.id"), nullable=True)
    size_bytes = db.Column(db.BigInteger, nullable=True)
    scanner = db.Column(db.String(64), default="trivy")
    scan_status = db.Column(db.String(32), default="not-scanned")
    critical_count = db.Column(db.Integer, default=0)
    high_count = db.Column(db.Integer, default=0)

class DeploymentEnvironment(Base):
    __tablename__ = "deployment_environments"
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id"), nullable=False, index=True)
    name = db.Column(db.String(64), nullable=False)  # development|testing|staging|production
    aws_account_hint = db.Column(db.String(128), default="")
    ecs_cluster = db.Column(db.String(255), default="")
    ecs_service = db.Column(db.String(255), default="")
    requires_approval = db.Column(db.Boolean, default=False)
    __table_args__ = (db.UniqueConstraint("project_id", "name", name="uq_env"),)

class Release(Base):
    __tablename__ = "releases"
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id"), nullable=False, index=True)
    version = db.Column(db.String(128), default="")
    commit_sha = db.Column(db.String(128), default="", index=True)
    image_digest = db.Column(db.String(255), default="")
    pipeline_id = db.Column(db.String(36), db.ForeignKey("pipelines.id"), nullable=True)
    environment = db.Column(db.String(64), default="production")
    status = db.Column(db.String(32), default="draft", index=True)
    requested_by = db.Column(db.String(36), nullable=True)
    requested_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_by = db.Column(db.String(36), nullable=True)
    def to_dict(self):
        d = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        for k in ("requested_at","created_at","updated_at"):
            v = d.get(k); d[k] = v.isoformat() if hasattr(v, "isoformat") and v else v
        return d

class ReleaseApproval(Base):
    __tablename__ = "release_approvals"
    release_id = db.Column(db.String(36), db.ForeignKey("releases.id"), nullable=False, index=True)
    user_id = db.Column(db.String(36), nullable=False)
    decision = db.Column(db.String(32), nullable=False)  # approved|rejected
    comment = db.Column(db.Text, default="")
    decided_at = db.Column(db.DateTime(timezone=True), default=now)

class Deployment(Base):
    __tablename__ = "deployments"
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id"), nullable=False, index=True)
    environment = db.Column(db.String(64), default="staging", index=True)
    release_id = db.Column(db.String(36), db.ForeignKey("releases.id"), nullable=True, index=True)
    image_digest = db.Column(db.String(255), default="")
    commit_sha = db.Column(db.String(128), default="")
    status = db.Column(db.String(32), default="pending", index=True)  # pending|deploying|deployed|failed|rolled-back|blocked
    strategy = db.Column(db.String(32), default="rolling")
    health_status = db.Column(db.String(32), default="unknown")  # unknown|healthy|unhealthy
    deployed_by = db.Column(db.String(36), nullable=True)
    approved_by = db.Column(db.String(36), nullable=True)
    started_at = db.Column(db.DateTime(timezone=True), nullable=True)
    finished_at = db.Column(db.DateTime(timezone=True), nullable=True)
    error = db.Column(db.Text, default="")
    previous_deployment_id = db.Column(db.String(36), nullable=True)
    rollback_of = db.Column(db.String(36), nullable=True)
    simulated = db.Column(db.Boolean, default=False)
    def to_dict(self):
        d = {c.name: getattr(self, c.name) for c in self.__table__.columns}
        for k in ("started_at","finished_at","created_at","updated_at"):
            v = d.get(k); d[k] = v.isoformat() if hasattr(v, "isoformat") and v else v
        return d

class InfrastructurePlan(Base):
    __tablename__ = "infrastructure_plans"
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id"), nullable=False, index=True)
    environment = db.Column(db.String(64), default="production")
    status = db.Column(db.String(32), default="pending", index=True)  # pending|validated|approved|rejected|applied|failed
    plan_hash = db.Column(db.String(128), default="")  # hash of reviewed plan artifact; apply must use same hash
    terraform_dir = db.Column(db.String(1024), default="")
    summary = db.Column(JSON, default=dict)
    error = db.Column(db.Text, default="")
    approved_by = db.Column(db.String(36), nullable=True)

class SecurityPolicy(Base):
    __tablename__ = "security_policies"
    name = db.Column(db.String(255), unique=True, nullable=False)
    description = db.Column(db.Text, default="")
    enabled = db.Column(db.Boolean, default=True)
    # e.g. {"block_critical": true, "block_high": true, "block_secrets": true, "block_unscanned_images": true, "min_coverage": 80, "gate_on_scanner_error": true}
    config = db.Column(JSON, default=dict)
    updated_by = db.Column(db.String(36), nullable=True)

class PolicyException(Base):
    __tablename__ = "policy_exceptions"
    project_id = db.Column(db.String(36), db.ForeignKey("projects.id"), nullable=True, index=True)
    finding_id = db.Column(db.String(36), db.ForeignKey("scan_results.id"), nullable=True, index=True)
    policy_name = db.Column(db.String(255), default="")
    justification = db.Column(db.Text, nullable=False)
    compensating_controls = db.Column(db.Text, default="")
    approved_by = db.Column(db.String(36), nullable=True)
    expires_at = db.Column(db.DateTime(timezone=True), nullable=False)
    revoked_at = db.Column(db.DateTime(timezone=True), nullable=True)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    user_id = db.Column(db.String(36), nullable=True, index=True)
    user_email = db.Column(db.String(255), default="")
    action = db.Column(db.String(128), index=True)
    resource_type = db.Column(db.String(128), default="")
    resource_id = db.Column(db.String(36), default="")
    details = db.Column(JSON, default=dict)
    ip = db.Column(db.String(64), default="")

class Notification(Base):
    __tablename__ = "notifications"
    user_id = db.Column(db.String(36), nullable=True, index=True)  # null = broadcast to admins
    title = db.Column(db.String(512), default="")
    message = db.Column(db.Text, default="")
    severity = db.Column(db.String(32), default="info")
    is_read = db.Column(db.Boolean, default=False)
    link = db.Column(db.String(512), default="")

class Integration(Base):
    __tablename__ = "integrations"
    kind = db.Column(db.String(64), nullable=False, index=True)  # gitlab|aws|slack|prometheus
    name = db.Column(db.String(255), default="")
    configured = db.Column(db.Boolean, default=False)
    config = db.Column(JSON, default=dict)  # secrets must be masked before return; never store raw tokens returned to UI
