# Administrator guide
First run: cp .env.example .env and replace SECRET_KEY, JWT_SECRET_KEY, POSTGRES_PASSWORD, GITLAB_WEBHOOK_TOKEN. Set SEED_DEMO=false outside local development (demo users admin@centrelocus.local etc. exist only when SEED_DEMO=true; change/disable them). Manage users/roles/policies in the Admin view; every sensitive action is written to audit_logs.
