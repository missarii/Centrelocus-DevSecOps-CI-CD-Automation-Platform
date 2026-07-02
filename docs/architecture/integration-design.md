# Integration design
Adapters: GitLab REST (backend/app/gitlab.py; fails explicitly without GITLAB_TOKEN, never fakes data), scanner parsers (backend/app/scanners.py), AWS via GitLab OIDC in CI templates (no AWS keys in the control plane).
Inbound: POST /api/v1/webhooks/gitlab (header X-Gitlab-Token equals GITLAB_WEBHOOK_TOKEN, constant-time compare), POST /api/v1/security/scans/ingest (real scanner JSON from CI).
