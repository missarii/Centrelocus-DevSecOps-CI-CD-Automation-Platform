# Rollback guide
Platform rollback (POST /api/v1/deployments/{id}/rollback) re-deploys the last healthy deployment digest for that project/environment; CI rollback job (templates/aws/rollback.yml) does the same in AWS with PREVIOUS_IMAGE_DIGEST.
ECS service also has deployment_circuit_breaker with rollback enabled. Database migrations are NOT reversed by app rollback: use backward-compatible expand-and-contract migrations.
