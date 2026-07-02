# Architecture decisions
- ADR-1: Integrate GitLab instead of building a CI engine. Reason: GitLab Runner already executes jobs; platform adds governance only.
- ADR-2: Scanners run in CI, platform only parses/normalizes real output (backend/app/scanners.py). Scanner error = status error, never pass.
- ADR-3: Immutable image digests (repository@sha256:...) for approval/deploy/rollback. Mutable tags only as build-time locators.
- ADR-4: Secrets masked at ingest (evidence_masked). Real secret values are never stored in findings.
- ADR-5: Production approval enforced server-side (release approver != requester) plus GitLab manual/tag rules and protected environment in templates.
