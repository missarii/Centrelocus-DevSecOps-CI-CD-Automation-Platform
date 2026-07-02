ROLES = {
    "super_admin": ["*"],
    "devops_admin": ["projects.read","projects.create","projects.update","repositories.connect","repositories.read","pipelines.read","pipelines.trigger","pipelines.cancel","pipelines.retry","infrastructure.plan","infrastructure.approve","deployments.read","deployments.create","deployments.rollback","releases.read","releases.request_approval","reports.read","audit_logs.read","security.findings.read","containers.read"],
    "security_admin": ["projects.read","repositories.read","pipelines.read","security.findings.read","security.findings.manage","security.policies.manage","containers.read","reports.read","audit_logs.read","releases.read"],
    "tech_lead": ["projects.read","projects.update","repositories.read","pipelines.read","pipelines.trigger","pipelines.retry","deployments.read","deployments.create","releases.read","releases.request_approval","security.findings.read","reports.read"],
    "developer": ["projects.read","repositories.read","pipelines.read","pipelines.trigger","deployments.read","releases.read","releases.request_approval","security.findings.read","containers.read"],
    "qa_engineer": ["projects.read","repositories.read","pipelines.read","deployments.read","releases.read","reports.read"],
    "release_manager": ["projects.read","pipelines.read","deployments.read","deployments.create","deployments.rollback","releases.read","releases.request_approval","releases.approve","reports.read"],
    "auditor": ["projects.read","repositories.read","pipelines.read","security.findings.read","deployments.read","releases.read","reports.read","audit_logs.read"],
    "management": ["projects.read","pipelines.read","deployments.read","releases.read","reports.read"],
}
def has_permission(role, perm):
    perms = ROLES.get(role, [])
    return "*" in perms or perm in perms
