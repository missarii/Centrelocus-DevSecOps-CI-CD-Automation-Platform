# Secret management
Gitleaks (pinned image, --redact, exit-code 1) runs in CI. Ingested findings are masked (evidence_masked): dashboard shows type, repo, file, commit, timestamp, remediation only — never the value. If a secret leaked, revoke/rotate it; deleting the line is not enough.
Platform secrets: .env only (see .env.example), JWT_SECRET_KEY and GITLAB_WEBHOOK_TOKEN required, SEED_DEMO=false outside local dev.
