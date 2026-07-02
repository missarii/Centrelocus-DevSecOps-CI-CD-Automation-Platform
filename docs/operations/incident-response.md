# Incident response
Failed health check after deploy: verify_staging / deploy wait fails the job; use platform rollback or templates/aws/rollback.yml with the last stable PREVIOUS_IMAGE_DIGEST. Exposed secret finding: revoke/rotate credential immediately, then remove from history. Scanner/tool failure: pipeline stays failed (fail-closed); fix tooling, never bypass with allow_failure.
