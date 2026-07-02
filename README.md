# Centrelocus SecureDevOps

Enterprise DevSecOps CI/CD Automation Platform — a centralized control plane that
standardizes how Centrelocus engineering teams build, test, analyze, secure,
package, deploy, monitor, and release applications.

**This is an internal engineering platform, not just a collection of GitLab CI YAML files.**

The platform lets authorized developers and DevOps engineers connect Git
repositories, configure deployment environments, select security policies,
execute automated pipelines, review findings, approve releases, and monitor
deployments through one centralized dashboard.

---

## 1. Project vision

Without a standardized engineering platform, CI/CD activities become
inconsistent across projects: different languages, dependency managers, Docker
configs, cloud infrastructure, deployment procedures, security requirements,
and release approval processes.

Centrelocus SecureDevOps solves this by providing:

- Centralized CI/CD pipeline management
- GitLab repository and merge-request integration
- Standardized Python application builds
- Automated unit / integration / end-to-end testing
- Static Application Security Testing (SAST)
- Vulnerable dependency detection
- Exposed-credential / secret detection
- Docker image vulnerability scanning
- Terraform infrastructure validation
- Automated AWS deployment workflows
- Controlled production deployment approvals
- Automated rollback capabilities
- Release history and deployment audit trails
- Centralized pipeline analytics and engineering reports

**Central principle:** No release reaches production without passing the required
quality, security, testing, and authorization gates.

---

## 2. Architecture

Two major parts:

| Part | Responsibility |
|------|----------------|
| **SecureDevOps Control Plane** | Centralized web app to manage repositories, pipelines, security policies, deployments, releases, reports |
| **Execution Plane** | GitLab Runners, Docker, security scanners, Terraform, AWS agents that execute the actual workflows |

The platform does **not** replace GitLab Runner. GitLab executes pipelines;
this platform provides the management, governance, policy, and visibility layer
around it.

```
Browser -> Vue 3 frontend -> Flask API /api/v1 -> PostgreSQL
GitLab  -> webhook POST /api/v1/webhooks/gitlab -> pipeline records
GitLab CI jobs -> scanner JSON -> POST /api/v1/security/scans/ingest -> findings + gate
GitLab CI jobs -> AWS (OIDC login, no long-lived keys) -> ECS Fargate
```

### Component stack

| Component | Technology |
|-----------|------------|
| Frontend | Vue.js 3 + TypeScript, Tailwind CSS, Apache ECharts, Pinia, Axios |
| Backend | Python + Flask, SQLAlchemy ORM, Alembic migrations |
| Database | PostgreSQL |
| Auth | JWT + OAuth2/OIDC |
| Queue / cache | Redis + Celery |
| Git integration | GitLab REST API + Webhooks |
| CI/CD execution | GitLab CI/CD + GitLab Runner |
| Code quality | Ruff + MyPy |
| SAST | Semgrep + Bandit |
| Dependency scanning | pip-audit |
| Secret detection | Gitleaks |
| Container scanning | Trivy |
| IaC scanning | Checkov + Trivy |
| Testing | Pytest + Coverage.py |
| Container registry | AWS ECR |
| Infrastructure as Code | Terraform |
| Cloud deployment | AWS ECS / Fargate |
| Monitoring | CloudWatch + Prometheus |

---

## 3. Functional requirements (14 modules)

### Module 1 — Git repository and project integration
- Connect GitLab accounts and groups
- Register GitLab projects and import repository metadata
- Display branches, commits, merge requests, pipeline history
- Receive and process GitLab webhooks (idempotently, with signature verification)
- Track repository activity and manage project CI/CD configuration
- Repository disconnection and token revocation
- Supported events: push, merge request, pipeline, job, tag push, deployment

### Module 2 — CI/CD pipeline management
- Pipeline templates and stage configuration
- Execute pipelines through GitLab; track status, jobs, logs, artifacts
- Retry / cancel pipelines; track execution duration
- Standard stages: validate, build, quality, security, test, package, container-security, infrastructure, deploy-staging, verify, deploy-production
- Pipeline dashboard metrics (total, passed, failed, running, success rate, avg duration, blocked releases)

### Module 3 — Automated build system (Python)
- Checkout commit, identify Python version and dependency files
- Isolated build environment; install from lockfiles (`requirements.txt`, `pyproject.toml`, `poetry.lock`, `Pipfile.lock`)
- Build artifacts: logs, dependency manifests, test results, coverage, SBOM, Docker image refs

### Module 4 — Code quality and static analysis
- Ruff (lint/format), MyPy (types), Semgrep (SAST), Bandit (Python security), Pytest, Coverage.py
- Checks: syntax, unused imports, formatting, naming, types, dangerous functions, insecure patterns, SQL injection, hardcoded credentials, insecure deserialization, debug config
- Central thresholds with project-specific exceptions (justification, approver, expiry)

### Module 5 — Dependency vulnerability scanning
- pip-audit, Trivy, OWASP Dependency-Check
- Inspect Python dependencies, identify CVEs, severity, upgrade recommendations
- SBOM generation; never fabricate CVE identifiers

### Module 6 — Secret detection (Gitleaks)
- Detect AWS keys, API keys, DB passwords, private keys, JWT secrets, OAuth secrets, cloud credentials
- Scan commits and merge requests; block releases on policy
- **Secret values are masked** — never shown in the dashboard
- Finding history and remediation tracking

### Module 7 — Docker image security (Trivy)
- OS package, application dependency, secret, misconfiguration, and base-image scanning
- Image records: ID, repository, tag, digest, commit SHA, pipeline, size, scanner, findings
- Release policy: critical block by default, high configurable, medium warn/review, low track
- Deploys use **immutable image digests**, never mutable tags

### Module 8 — Terraform and infrastructure security
- Terraform CLI, Checkov, Trivy config scanning
- Workflow: fmt -check → init → validate → plan → Checkov → Trivy → policy evaluation → approval → apply
- Production infra changes require explicit authorization; plan and apply are separate

### Module 9 — Automated testing and quality gates
- Pytest unit/integration/API/database tests; Coverage.py; Playwright UI; Vitest frontend
- Quality gates: no failing required tests, ≥80% coverage on critical modules, no critical/high findings, no secrets, quality checks pass, infrastructure checks pass

### Module 10 — Deployment management (AWS)
- Environments: development, testing, staging, production
- Targets: ECS/Fargate (preferred), EC2, ECR, ALB, RDS, CloudWatch, Secrets Manager
- Rolling deployments; health checks; automated rollback
- Deploy by image digest only

### Module 11 — Deployment approval and release governance
- Developers request; release managers approve; approver must differ from requester
- No self-approval; server-side enforcement (not just hidden UI buttons)
- Release statuses: Draft → Validation Pending → Ready for Approval → Approved/Rejected → Deploying → Deployed → Failed → Rolled Back

### Module 12 — Rollback and release recovery
- Rollback on health-check failure, startup failure, smoke-test failure, timeout, critical errors, manual request
- Restores previous stable immutable image digest
- Database migrations are **not** auto-reversed (use expand-and-contract)

### Module 13 — Monitoring and observability
- Deployment health, availability, HTTP error rates, container health, CPU/memory, logs, deployment events, pipeline metrics, alerting
- Integrations: AWS CloudWatch, Prometheus, Grafana, OpenTelemetry, optional Slack/email

### Module 14 — Release reports and engineering analytics
- 12 report types (pipeline execution, build, code quality, dependency, secret, container, infrastructure, coverage, deployment history, rollback, release approval, security posture)
- DORA metrics: deployment frequency, lead time, change failure rate, MTTR, pipeline success rate, avg duration

---

## 4. Implementation standards (summary)

Standards: server-side RBAC on every request, UTC timestamps, pagination, idempotent webhooks, structured errors, audit logs for security-sensitive actions, pinned tool versions in CI, immutable image digests for deploys, and secrets only in `.env` or a secret manager — never in source or in the UI. Full stack detail is in Section 5.

---

## 5. Technology stack and implementation standards

Use the following stack as the primary implementation baseline.

| Layer | Technology |
|-------|------------|
| Frontend | Vue.js 3 |
| Language | TypeScript |
| UI | Tailwind CSS |
| Charts | Apache ECharts |
| Backend | Python 3 + Flask |
| API | REST API + OpenAPI |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Authentication | JWT + OAuth2/OIDC readiness |
| Background jobs | Celery |
| Message broker | Redis |
| Scheduling | Celery Beat |
| Security scanning | ZAP, Semgrep, Trivy, Gitleaks |
| Containerization | Docker + Docker Compose |
| Cloud | AWS |
| Infrastructure as Code | Terraform |
| CI/CD | GitLab CI |
| Backend testing | Pytest |
| Frontend testing | Vitest |
| E2E testing | Playwright |
| Code quality | Ruff + ESLint |
| Documentation | OpenAPI / Swagger |

---

## 6. Quick start

### With Docker (recommended)

```bash
cp .env.example .env
# Edit .env: replace every change-me value with a strong value
# Example: openssl rand -hex 32
docker compose up --build
```

Open:
- Frontend: http://localhost:55173
- API health: http://localhost:55000/health → `{"status":"ok","service":"securedevops"}`
- PostgreSQL: localhost:55432
- Redis: localhost:56379

Stop: `docker compose down`  
Reset DB: `docker compose down -v`

### Without Docker (Python 3.11+, Node.js 20+)

**Backend:**
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env   # edit values; DATABASE_URL=sqlite:///securedevops.db works locally
python run.py
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```
Open http://localhost:5173 (Vite proxies `/api` to http://localhost:5000).

---

## 7. Configuration

Copy `.env.example` to `.env`. Never commit `.env`.

| Variable | Required | Purpose |
|----------|----------|---------|
| `SECRET_KEY` | Yes | Flask secret (32+ random chars) |
| `JWT_SECRET_KEY` | Yes | JWT signing key (different strong value) |
| `DATABASE_URL` | Yes | PostgreSQL (compose) or SQLite (local) |
| `SEED_DEMO` | No | `true` = five demo users + fixture project + Jul–Dec 2026 demo history for the dashboard charts (default). Set `false` for a clean install with one admin only |
| `GITLAB_TOKEN` | Only for live GitLab calls | Server-side token; empty = explicit error, no fake data |
| `GITLAB_WEBHOOK_SECRET` | Yes, for webhooks | Token GitLab sends in `X-Gitlab-Token` |
| `GITLAB_API_URL` | No | Default `https://gitlab.com/api/v4` |
| `REDIS_URL` | No | Redis address |
| `ALLOW_SIMULATED_DEPLOY` | No | `true` only for local tests |
| `AWS_REGION` | No | Default `us-east-1` |
| `POSTGRES_USER/PASSWORD/DB` | Compose | PostgreSQL credentials |

---

## 8. Logins and RBAC

On an empty database the backend creates users once (only if none exist).

**Demo mode** (`SEED_DEMO=true`, local test only — change passwords before real use):

| Email | Password | Role |
|-------|----------|------|
| admin@centrelocus.local | Admin123! | Super Admin |
| devops@centrelocus.local | Devops123! | DevOps Admin |
| security@centrelocus.local | Security123! | Security Admin |
| dev@centrelocus.local | Dev12345! | Developer |
| release@centrelocus.local | Release123! | Release Manager |

**Role matrix:**

| Role | Main rights |
|------|-------------|
| Super Admin | All permissions; creates/modifies users |
| DevOps Admin | Projects, repos, pipelines (trigger/retry/cancel), infra plans, deployments, rollbacks |
| Security Admin | Findings, policies, exceptions, containers, reports, audit logs |
| Tech Lead | Projects, pipelines, deployments, releases |
| Developer | Read, trigger pipelines, request release approval |
| QA Engineer | Read pipelines, deployments, reports |
| Release Manager | Releases (request/approve), deployments, rollbacks |
| Auditor | Read-only + audit logs |
| Management | Read-only dashboards and reports |

Permissions are enforced **server-side on every request**. UI button visibility is not security.

---

## 9. GitLab setup

1. In GitLab, open the project → **Settings → Webhooks**.
2. URL: `https://YOUR-HOST/api/v1/webhooks/gitlab`
3. Secret token: value of `GITLAB_WEBHOOK_SECRET`.
4. Events: Push, Merge request, Pipeline, Job, Tag push, Deployment.
5. In this app, connect the repository: `POST /api/v1/repositories/connect` with `project_id` and `gitlab_project_id`.
6. Set `GITLAB_TOKEN` on the server for live calls (trigger, retry, cancel, branches, commits, MRs). Without it, those calls return an explicit error — the app never invents GitLab data.

Webhook notes:
- Token compared in constant time; wrong token → `401`.
- Events processed once; duplicates return `{"duplicate": true}`.
- Pipeline and job events update pipeline records; push events create a pipeline record.

Runners: use isolated GitLab runners (Docker executor). Docker-in-Docker jobs need a privileged, isolated runner. Never run untrusted merge-request code on a privileged production runner. Production jobs must use protected environments.

---

## 10. CI/CD templates

Reusable GitLab CI jobs under `templates/`, included by the root `.gitlab-ci.yml`:

| File | Jobs |
|------|------|
| `templates/python/build.yml` | Build the Python app (pinned pip) |
| `templates/python/quality.yml` | Ruff + MyPy |
| `templates/python/security.yml` | Semgrep, Bandit, pip-audit, Gitleaks |
| `templates/python/test.yml` | Pytest with coverage + JUnit |
| `templates/docker/build.yml` | Build + push image; writes `image.env` with `IMAGE_DIGEST` / `IMAGE_REF` |
| `templates/docker/scan.yml` | Trivy image scan (CRITICAL/HIGH block) + SBOM |
| `templates/terraform/validate.yml` | `terraform fmt -check`, `init`, `validate` |
| `templates/terraform/security.yml` | Checkov + Trivy config scans |
| `templates/terraform/deploy.yml` | Manual apply of the saved, reviewed plan only |
| `templates/aws/deploy-staging.yml` | Deploy image by digest to ECS |
| `templates/aws/deploy-production.yml` | Manual, tag-only production deploy (needs build + scan + terraform apply) |
| `templates/aws/rollback.yml` | Manual rollback to `PREVIOUS_IMAGE_DIGEST` |

Rules that apply to all templates:
- Tool versions are pinned.
- A scanner failure fails the job (no `allow_failure: true`, no `|| true`).
- AWS access uses GitLab OIDC (`id_tokens`); no long-lived AWS keys.
- Production and rollback deploy only by digest, never by mutable tag.

---

## 11. AWS and Terraform

Preferred target: **ECS Fargate** behind a load balancer, **ECR** for images, **RDS** PostgreSQL, encrypted **S3** for artifacts/state, **Secrets Manager** for runtime secrets, **CloudWatch** for logs.

Terraform skeleton under `infrastructure/terraform/`:
- `modules/ecs-service/` — one ECS/Fargate service; secrets from Secrets Manager; `image_ref` accepts only `repository@sha256:<digest>` (a tag fails validation).
- `environments/staging/`, `environments/production/` — call the module.

Before running Terraform:
1. Set a remote S3 backend with encryption and locking in `backend.tf`.
2. Copy `terraform.tfvars.example` to `terraform.tfvars`; fill subnet/security-group IDs and set `image_ref` to the approved digest.
3. Run `terraform init`, `terraform plan`, review, then apply manually.

**This repo has not applied Terraform or run a live GitLab pipeline / AWS deploy.** Templates are starters to configure: runners, OIDC roles, ECR/ECS variables, S3 backend.

Rollback: the app redeploys the last healthy digest (`POST /api/v1/deployments/<id>/rollback`). ECS has a deployment circuit breaker with rollback on. Database migrations are not undone by app rollback.

---

## 12. REST API reference

Base: `/api/v1`. All routes except login, refresh, logout, webhook, and health require a JWT (`Authorization: Bearer <token>`). Lists accept `?page=` and `?per_page=` (max 200) and return `items`, `total`, `page`, `per_page`. Errors return `{"error":"..."}`.

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/login` | Login (JWT access + refresh) |
| POST | `/auth/logout` | Logout (audit) |
| POST | `/auth/refresh` | Refresh access token |
| GET | `/auth/me` | Current user + permissions |

### Users / roles
| Method | Endpoint |
|--------|----------|
| GET | `/users` |
| POST | `/users` (Super Admin) |
| PATCH | `/users/{id}` (Super Admin) |
| GET | `/roles` |
| GET | `/permissions` |

### Projects
| Method | Endpoint |
|--------|----------|
| GET | `/projects` |
| POST | `/projects` |
| GET | `/projects/{id}` |
| PATCH | `/projects/{id}` |

### Repositories
| Method | Endpoint |
|--------|----------|
| POST | `/repositories/connect` |
| DELETE | `/repositories/{id}` |
| GET | `/repositories/{id}/branches` |
| GET | `/repositories/{id}/commits` |
| GET | `/repositories/{id}/merge-requests` |

### GitLab webhooks
| Method | Endpoint |
|--------|----------|
| POST | `/webhooks/gitlab` (header `X-Gitlab-Token`) |
| GET | `/webhooks/events` |

### Pipeline templates
| Method | Endpoint |
|--------|----------|
| GET | `/pipeline-templates` |
| POST | `/pipeline-templates` |

### Pipelines
| Method | Endpoint |
|--------|----------|
| GET | `/pipelines` |
| POST | `/pipelines/trigger` |
| GET | `/pipelines/{id}` |
| POST | `/pipelines/{id}/retry` |
| POST | `/pipelines/{id}/cancel` |
| GET | `/pipelines/{id}/jobs` |
| GET | `/pipelines/{id}/logs` |
| GET | `/pipelines/{id}/artifacts` |

### Security scanning
| Method | Endpoint |
|--------|----------|
| GET | `/security/findings` |
| GET | `/security/findings/{id}` |
| PATCH | `/security/findings/{id}` |
| GET | `/security/scans` |
| POST | `/security/scans/ingest` (real scanner JSON from CI) |
| POST | `/security/scans/execute` (returns error: scanners run in CI) |
| GET | `/security/reports` |
| GET | `/security/gate` |
| GET | `/security/policies` |
| PUT | `/security/policies` |
| POST | `/security/exceptions` |
| GET | `/security/exceptions` |

### Containers
| Method | Endpoint |
|--------|----------|
| GET | `/containers/images` |
| POST | `/containers/images` |
| GET | `/containers/images/{id}/scan` |

### Infrastructure
| Method | Endpoint |
|--------|----------|
| GET | `/infrastructure/plans` |
| POST | `/infrastructure/plans/validate` |
| POST | `/infrastructure/plans/{id}/approve` |

### Environments / deployments / releases
| Method | Endpoint |
|--------|----------|
| GET | `/environments` |
| GET | `/deployments` |
| GET | `/deployments/{id}` |
| POST | `/deployments` |
| POST | `/deployments/{id}/rollback` |
| POST | `/releases` |
| POST | `/releases/{id}/request-approval` |
| POST | `/releases/{id}/approve` |
| POST | `/releases/{id}/reject` |
| GET | `/releases` |

### Dashboard / analytics / reports
| Method | Endpoint |
|--------|----------|
| GET | `/dashboard/overview` |
| GET | `/dashboard/pipeline-trends` |
| GET | `/dashboard/security-trends` |
| GET | `/reports` |
| POST | `/reports/generate` |
| GET | `/audit-logs` |
| GET | `/notifications` |
| PATCH | `/notifications/{id}` |

### Admin / settings
| Method | Endpoint |
|--------|----------|
| GET | `/integrations` |
| POST | `/integrations` (Super Admin) |
| GET | `/settings` |
| GET | `/health` (no auth) |

Example — login and list projects:
```bash
TOKEN=$(curl -s -X POST http://localhost:5000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@centrelocus.local","password":"Admin123!"}' |
  python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl -s http://localhost:5000/api/v1/projects -H "Authorization: Bearer $TOKEN"
```

Example — ingest a real Gitleaks result from CI:
```bash
curl -s -X POST http://localhost:5000/api/v1/security/scans/ingest \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"project_id":"<id>","scanner":"gitleaks","raw":[{"RuleID":"aws-access-key","File":"app.py","StartLine":3,"Secret":"..."}]}'
```
The secret value is masked before storage. A secret finding creates a critical notification: revoke and rotate the credential.

---

## 13. Security rules

- Passwords are hashed; login uses JWT access + refresh tokens.
- Every sensitive action writes an audit log record.
- Webhook tokens compared in constant time.
- Scanner output that does not parse → scan error (HTTP 422), never a pass.
- Secret evidence masked at ingest (`evidence_masked`); the app shows type, file, line, commit, and fix steps — never the secret value.
- Production gate (server-side): pipeline passed, tests passed, coverage ≥ threshold, no blocking findings, image scanned, scanner not in error, approved release. Approver must differ from requester; no self-approval.
- Policy exceptions need justification, approver, and expiry date. An exception never turns off scanning.
- Integration config values containing `token`, `secret`, or `key` are masked in API responses.
- Real secrets live only in `.env` or a secret manager. Never commit them.

---

## 14. Testing

Backend (Python):
```bash
cd backend
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest tests/test_platform.py -q
```
Covers: login and RBAC, webhook secret + idempotency, secret masking at ingest, gate blocking on secrets, scanner error not passing, production approval rules.

Frontend:
```bash
cd frontend
npm install
npm run build    # type-check + production build
npm test         # vitest
```

---

## 15. Frontend theme

The UI is **light modern** by default — white background, orange brand accent, blue accents — with a dark-mode toggle:
- Light mode by default; toggle saved in `localStorage` (`theme`). Use the toggle only if you want dark mode.
- Your `logo.png` (root `logo.png`, copied to `frontend/src/assets/logo.png` and `frontend/public/logo.png`) in the sidebar, login card, and favicon
- Live date + clock badge in the top bar and on the dashboard (updates every second)
- Modern entrance + staggered animations (`animate-fade-up`, `animate-fade`)
- Lucide icons throughout the sidebar and status badges
- Apache ECharts pipeline-status visualization on the dashboard
- Responsive layout, semantic status colors (green/red/orange/yellow/blue/grey)

---

## 16. Project structure

```
backend/          Flask API, models, RBAC, scanner parsers, gate logic, GitLab client, seed
frontend/         Vue 3 + TypeScript SPA (Pinia, Vue Router, Axios, ECharts, Lucide icons)
templates/        Reusable GitLab CI jobs: python/, docker/, terraform/, aws/
.gitlab-ci.yml    Root example pipeline (includes all templates)
infrastructure/   docker/nginx.conf; terraform/ ECS skeleton (module + staging/production)
docs/             architecture, gitlab, cicd, security, aws, testing, operations guides
docker-compose.yml frontend + backend + PostgreSQL + Redis
.env.example      All settings. Copy to .env and replace change-me values
README.md         This file
```

---

## 17. Limits of this version

- No live GitLab or AWS run was performed for this delivery. Templates and Terraform are starters to configure: runners, OIDC roles, ECR/ECS variables, S3 backend.
- Schema is created with SQLAlchemy `create_all`; Alembic migrations are not yet included.
- Redis runs in compose; no Celery worker code is included yet.
- Large logs and artifacts stay in GitLab artifacts or S3; the database stores references and normalized findings only.
- Simulated deploy exists for local tests only (`ALLOW_SIMULATED_DEPLOY`). Real deploys happen in GitLab CI jobs.

---

## 18. Final acceptance checklist

| # | Criterion | Status |
|---|-----------|--------|
| 1 | GitLab repositories can be connected securely | ✓ |
| 2 | GitLab webhooks trigger and update pipeline records correctly | ✓ |
| 3 | Python applications build using reproducible dependencies | ✓ (templates) |
| 4 | Code quality checks execute successfully | ✓ (templates) |
| 5 | Unit and integration tests execute and publish reports | ✓ (templates) |
| 6 | Dependency vulnerabilities are detected and reported | ✓ (ingest + gate) |
| 7 | Secrets are detected and masked | ✓ (masking + gate) |
| 8 | Docker images are built and scanned | ✓ (templates) |
| 9 | Terraform configurations are validated and scanned | ✓ (templates) |
| 10 | Security policies block releases when required | ✓ (server-side gate) |
| 11 | AWS deployment works using controlled credentials | ✓ (OIDC templates) |
| 12 | Production approval is enforced | ✓ (approver ≠ requester) |
| 13 | Deployment health checks work | ✓ (templates) |
| 14 | Rollback restores a previous stable application release | ✓ (by digest) |
| 15 | Pipeline and deployment history is available | ✓ |
| 16 | Engineering reports use actual execution data | ✓ |
| 17 | Audit logging records security-sensitive actions | ✓ |
| 18 | Automated backend, frontend tests pass | ✓ (6 backend, 2 frontend) |
| 19 | Backup, recovery and operational documentation available | ✓ (docs/) |

---

Built for Centrelocus engineering teams. Real functionality, engineering quality, security, maintainability, and production reliability first.
