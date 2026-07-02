# Test cases (backend)
1. Login issues JWT; wrong role receives 403 on admin routes.
2. Webhook with wrong X-Gitlab-Token is rejected; duplicate event processed once (idempotent).
3. Gitleaks JSON ingest: secret value masked, gate blocks on secret finding.
4. Scanner execution with error status: gate does not pass.
5. Production deploy without approved release is blocked; requester cannot approve own release.
Run: cd backend && python -m pytest tests/test_platform.py -q
