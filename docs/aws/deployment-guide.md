# AWS deployment guide
Preferred target: ECS Fargate behind ALB, ECR for images, RDS PostgreSQL, S3 (encrypted) for artifacts/state, Secrets Manager for runtime secrets, CloudWatch logs.
GitLab authenticates with OIDC id_tokens (aud sts.amazonaws.com) assuming one least-privilege role per environment; no long-lived AWS keys in CI variables. Required vars are listed at the top of templates/aws/*.yml.
Terraform skeleton: infrastructure/terraform/modules/ecs-service + environments/{staging,production}. Set remote S3 backend (encryption+locking) in backend.tf before init. It has NOT been applied as part of this MVP.
