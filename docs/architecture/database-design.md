# Database design
SQLAlchemy models in backend/app/models.py: users/roles (RBAC by permission strings in backend/app/rbac.py), projects, repositories, repository_events (unique fingerprint for idempotent webhooks), pipelines/jobs, scan_executions/scan_results, container_images, environments, releases/release_approvals, deployments, infrastructure_plans, security_policies/policy_exceptions, audit_logs, notifications, integrations, project_members.
MVP uses db.create_all(); Alembic is not generated yet. Large logs/artifacts stay in GitLab artifacts/S3; only references/metadata in PostgreSQL.
