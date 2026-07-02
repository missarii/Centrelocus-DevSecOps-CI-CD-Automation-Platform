# Backup and recovery
PostgreSQL: scheduled dumps/PITR per org policy; Terraform state in encrypted S3 with locking. Recovery of a release = redeploy previous immutable digest. DB schema recovery is a separate migration procedure (expand-and-contract), not automatic rollback.
