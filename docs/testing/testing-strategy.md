# Testing strategy
Backend: pytest (backend/tests/test_platform.py) covers JWT/RBAC, webhook secret+idempotency, scanner ingest masking/gate, scanner-error handling, production approval separation.
Frontend: vitest smoke test (frontend/tests/smoke.test.ts).
E2E (Playwright) is defined in CI templates expectations but not automated in this MVP.
