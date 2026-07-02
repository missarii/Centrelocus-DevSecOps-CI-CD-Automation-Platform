# System architecture
Control plane: Vue 3 SPA (frontend/) + Flask REST API (backend/app/routes.py, /api/v1) + PostgreSQL.
Execution plane: GitLab CI runs build/test/scans/deploy (templates/, .gitlab-ci.yml); SecureDevOps never executes jobs itself and never fabricates results.
Flow: GitLab webhook (X-Gitlab-Token, idempotent) creates pipeline records. CI jobs ingest real scanner JSON via POST /api/v1/security/scans/ingest. Server-side gates (backend/app/services.py) block production deploy unless pipeline passed, coverage/policy OK, image scanned by digest, and an approved release exists by a different user than the requester.
